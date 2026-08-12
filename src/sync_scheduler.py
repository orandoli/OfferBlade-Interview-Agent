"""
sync_scheduler.py — 后台轮询与同步协程管理器
实现线程安全的 GitHub 知识库增量爬取与向量库入库调度，
并持久化同步日志供前端和健康检查查询。
"""

import asyncio
import json
import logging
import os
import threading
from datetime import datetime, timezone

from config import AUTO_SYNC_ENABLED, SYNC_INTERVAL_HOURS
from src.crawler import crawl_github_sources
from src.ingest import run_ingest

logger = logging.getLogger(__name__)

_sync_lock = threading.Lock()
_scheduler_task: asyncio.Task | None = None

SYNC_LOG_PATH = os.path.join("data", "sync_log.json")
MAX_SYNC_LOG_ENTRIES = 50


def _load_sync_log() -> list[dict]:
    if os.path.exists(SYNC_LOG_PATH):
        try:
            with open(SYNC_LOG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    return []


def _save_sync_log(log: list[dict]):
    os.makedirs(os.path.dirname(SYNC_LOG_PATH), exist_ok=True)
    with open(SYNC_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log[-MAX_SYNC_LOG_ENTRIES:], f, ensure_ascii=False, indent=2)


def _append_sync_record(trigger: str, success: bool, error_msg: str | None = None,
                        details: dict | None = None):
    log = _load_sync_log()
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "trigger": trigger,
        "success": success,
    }
    if error_msg:
        record["error"] = error_msg
    if details:
        record["details"] = details
    log.append(record)
    _save_sync_log(log)


def get_sync_status() -> dict:
    """返回当前同步状态和最近的同步记录"""
    log = _load_sync_log()
    is_running = _sync_lock.locked()
    last_sync = log[-1] if log else None

    return {
        "auto_sync_enabled": AUTO_SYNC_ENABLED,
        "sync_interval_hours": SYNC_INTERVAL_HOURS,
        "is_syncing": is_running,
        "last_sync": last_sync,
        "recent_syncs": log[-10:],
        "total_syncs": len(log),
    }


def run_sync_safely(trigger_source: str, details: dict | None = None) -> bool:
    """
    线程安全地运行同步流程

    Args:
        trigger_source: 触发来源（例如 "定时调度器" 或 "GitHub Webhook"）
        details: 额外信息（如 Webhook payload 摘要）

    Returns:
        bool: 是否成功运行同步
    """
    if not _sync_lock.acquire(blocking=False):
        logger.warning(f"⏰ [{trigger_source}] 触发同步失败：已有同步任务正在运行中，跳过本次同步。")
        _append_sync_record(trigger_source, False, "已有同步任务正在运行中", details)
        return False

    try:
        logger.info(f"⏰ [{trigger_source}] 开始抓取上游知识库...")
        crawl_github_sources()
        logger.info(f"⏰ [{trigger_source}] 开始向量入库...")
        run_ingest(rebuild=False)
        logger.info(f"✅ [{trigger_source}] 同步更新完成！")
        _append_sync_record(trigger_source, True, details=details)
        return True
    except Exception as e:
        logger.error(f"❌ [{trigger_source}] 同步过程中发生错误: {e}")
        _append_sync_record(trigger_source, False, str(e), details)
        return False
    finally:
        _sync_lock.release()


async def sync_loop():
    """定时自动同步的后台协程循环"""
    if not AUTO_SYNC_ENABLED:
        return

    interval_seconds = SYNC_INTERVAL_HOURS * 3600
    logger.info(f"⏰ 后台定时同步已启用，同步周期: {SYNC_INTERVAL_HOURS} 小时 ({interval_seconds} 秒)")

    while True:
        try:
            await asyncio.sleep(interval_seconds)
            await asyncio.to_thread(run_sync_safely, "定时调度器")
        except asyncio.CancelledError:
            logger.info("⏰ 后台定时同步任务已被取消")
            break
        except Exception as e:
            logger.error(f"❌ 后台定时同步发生异常: {e}")
            await asyncio.sleep(60)


def start_sync_scheduler() -> asyncio.Task | None:
    """启动后台定时同步任务"""
    global _scheduler_task
    if AUTO_SYNC_ENABLED:
        if _scheduler_task is None or _scheduler_task.done():
            _scheduler_task = asyncio.create_task(sync_loop())
            return _scheduler_task
    return None


def stop_sync_scheduler():
    """取消并停止后台定时同步任务"""
    global _scheduler_task
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()
        _scheduler_task = None
