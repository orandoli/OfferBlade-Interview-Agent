import unittest
import hmac
import hashlib
import json
import os
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from src.api import app, verify_signature
from src.sync_scheduler import (
    run_sync_safely, _sync_lock, start_sync_scheduler, stop_sync_scheduler,
    get_sync_status, _load_sync_log, _save_sync_log, _append_sync_record,
    SYNC_LOG_PATH,
)


class SyncAndWebhookTests(unittest.TestCase):

    def test_verify_signature_correct(self):
        secret = "testsecret"
        body = b"hello world payload"
        mac = hmac.new(secret.encode("utf-8"), msg=body, digestmod=hashlib.sha256)
        signature = "sha256=" + mac.hexdigest()

        self.assertTrue(verify_signature(body, signature, secret))

    def test_verify_signature_incorrect(self):
        secret = "testsecret"
        body = b"hello world payload"
        signature = "sha256=wrongsignature"

        self.assertFalse(verify_signature(body, signature, secret))
        self.assertFalse(verify_signature(body, "", secret))
        self.assertFalse(verify_signature(body, "invalid_format", secret))

    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    def test_run_sync_safely_lock_mechanism(self, mock_ingest, mock_crawl):
        if _sync_lock.locked():
            _sync_lock.release()

        res = run_sync_safely("测试来源")
        self.assertTrue(res)
        mock_crawl.assert_called_once()
        mock_ingest.assert_called_once_with(rebuild=False)

        _sync_lock.acquire()
        try:
            mock_crawl.reset_mock()
            mock_ingest.reset_mock()
            res_locked = run_sync_safely("并发测试来源")
            self.assertFalse(res_locked)
            mock_crawl.assert_not_called()
            mock_ingest.assert_not_called()
        finally:
            _sync_lock.release()

    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    def test_run_sync_safely_records_log(self, mock_ingest, mock_crawl):
        if _sync_lock.locked():
            _sync_lock.release()

        res = run_sync_safely("日志测试", {"repo": "test/repo"})
        self.assertTrue(res)

        log = _load_sync_log()
        self.assertGreater(len(log), 0)
        last = log[-1]
        self.assertEqual(last["trigger"], "日志测试")
        self.assertTrue(last["success"])
        self.assertEqual(last["details"]["repo"], "test/repo")

    @patch("src.sync_scheduler.crawl_github_sources", side_effect=RuntimeError("network error"))
    @patch("src.sync_scheduler.run_ingest")
    def test_run_sync_safely_records_failure(self, mock_ingest, mock_crawl):
        if _sync_lock.locked():
            _sync_lock.release()

        res = run_sync_safely("失败测试")
        self.assertFalse(res)

        log = _load_sync_log()
        last = log[-1]
        self.assertEqual(last["trigger"], "失败测试")
        self.assertFalse(last["success"])
        self.assertIn("network error", last["error"])

    def test_get_sync_status_structure(self):
        status = get_sync_status()
        self.assertIn("auto_sync_enabled", status)
        self.assertIn("sync_interval_hours", status)
        self.assertIn("is_syncing", status)
        self.assertIn("last_sync", status)
        self.assertIn("recent_syncs", status)
        self.assertIn("total_syncs", status)

    @patch("src.api.verify_signature")
    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    @patch("src.api.components", {"vectorstore": MagicMock()})
    def test_webhook_endpoint_validation(self, mock_ingest, mock_crawl, mock_verify):
        client = TestClient(app)

        with patch("config.GITHUB_WEBHOOK_SECRET", "my_secret"):
            resp = client.post("/api/webhook/github", json={"event": "push"})
            self.assertEqual(resp.status_code, 401)
            self.assertIn("缺失 GitHub 签名", resp.json()["detail"])

            mock_verify.return_value = False
            resp = client.post(
                "/api/webhook/github",
                json={"event": "push"},
                headers={"X-Hub-Signature-256": "sha256=invalid"}
            )
            self.assertEqual(resp.status_code, 401)
            self.assertIn("签名校验失败", resp.json()["detail"])

            mock_verify.return_value = True
            resp = client.post(
                "/api/webhook/github",
                json={"ref": "refs/heads/main", "commits": [{"added": ["a.md"], "modified": [], "removed": []}], "repository": {"full_name": "test/repo"}},
                headers={"X-Hub-Signature-256": "sha256=valid"}
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["status"], "success")

    @patch("src.api.verify_signature", return_value=True)
    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    @patch("src.api.components", {"vectorstore": MagicMock()})
    def test_webhook_ping_event(self, mock_ingest, mock_crawl, mock_verify):
        client = TestClient(app)
        with patch("config.GITHUB_WEBHOOK_SECRET", ""):
            resp = client.post(
                "/api/webhook/github",
                json={},
                headers={"X-GitHub-Event": "ping"},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["message"], "pong")

    @patch("src.api.verify_signature", return_value=True)
    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    @patch("src.api.components", {"vectorstore": MagicMock()})
    def test_webhook_skips_non_main_branch(self, mock_ingest, mock_crawl, mock_verify):
        client = TestClient(app)
        with patch("config.GITHUB_WEBHOOK_SECRET", ""):
            resp = client.post(
                "/api/webhook/github",
                json={"ref": "refs/heads/feature-branch", "commits": [{"added": ["a.md"], "modified": [], "removed": []}]},
                headers={"X-GitHub-Event": "push"},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["status"], "skipped")

    @patch("src.api.components", {"vectorstore": MagicMock()})
    def test_sync_status_endpoint(self, ):
        client = TestClient(app)
        with patch("config.API_KEY_REQUIRED", False):
            resp = client.get("/api/sync/status")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn("auto_sync_enabled", data)
            self.assertIn("is_syncing", data)
            self.assertIn("recent_syncs", data)

    @patch("src.sync_scheduler.crawl_github_sources")
    @patch("src.sync_scheduler.run_ingest")
    @patch("src.api.components", {"vectorstore": MagicMock()})
    def test_sync_trigger_endpoint(self, mock_ingest, mock_crawl):
        client = TestClient(app)
        with patch("config.API_KEY_REQUIRED", False):
            resp = client.post("/api/sync/trigger")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["status"], "success")

    @patch("src.sync_scheduler.AUTO_SYNC_ENABLED", True)
    @patch("src.sync_scheduler.sync_loop")
    def test_scheduler_lifecycle(self, mock_sync_loop):
        with patch("asyncio.create_task") as mock_create_task:
            task = start_sync_scheduler()
            self.assertIsNotNone(task)
            mock_create_task.assert_called_once()

            stop_sync_scheduler()


if __name__ == "__main__":
    unittest.main()
