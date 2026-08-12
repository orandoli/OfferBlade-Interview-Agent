"""
crawler.py — 从 GitHub 抓取 Markdown 面试题文档
支持：
  - 按仓库目录批量抓取 .md 文件
  - 自动去重、保存到本地
"""

import os
import sys
import time
import logging
import requests
from config import GITHUB_TOKEN, RAW_DATA_DIR, GITHUB_SOURCES
from src.logger import setup_logging

logger = logging.getLogger(__name__)


def _get_headers():
    headers = {"Accept": "application/vnd.github.v3+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    return headers


def list_md_files(owner: str, repo: str, path: str) -> list[dict]:
    """列出 GitHub 仓库某目录下所有 .md 文件（递归）"""
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    resp = requests.get(url, headers=_get_headers(), timeout=15)

    if resp.status_code == 404:
        logger.warning(f"⚠️ 路径不存在: {owner}/{repo}/{path}")
        return []
    resp.raise_for_status()

    files = []
    for item in resp.json():
        if item["type"] == "file" and item["name"].endswith(".md"):
            files.append(item)
        elif item["type"] == "dir":
            # 递归子目录
            files.extend(list_md_files(owner, repo, item["path"]))
            time.sleep(0.3)  # 防止触发 GitHub API 限速

    return files


def download_file(raw_url: str) -> str | None:
    """下载原始 Markdown 内容"""
    try:
        resp = requests.get(raw_url, timeout=15)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        logger.error(f"❌ 下载失败 {raw_url}: {e}")
        return None


def crawl_github_sources(sources: list[tuple] = None):
    """
    批量抓取 GitHub 知识库
    sources: [(owner, repo, path, label), ...]
    """
    if sources is None:
        sources = GITHUB_SOURCES

    os.makedirs(RAW_DATA_DIR, exist_ok=True)
    total_saved = 0
    total_updated = 0

    for owner, repo, path, label in sources:
        logger.info(f"📚 开始抓取 [{label}] {owner}/{repo}/{path}")
        save_dir = os.path.join(RAW_DATA_DIR, label)
        os.makedirs(save_dir, exist_ok=True)

        try:
            md_files = list_md_files(owner, repo, path)
        except Exception as e:
            logger.error(f"❌ 获取文件列表失败: {e}")
            continue

        logger.info(f"发现 {len(md_files)} 个 .md 文件")

        for file_info in md_files:
            file_name = file_info["name"]
            raw_url = file_info["download_url"]
            save_path = os.path.join(save_dir, file_name)

            content = download_file(raw_url)
            if not content:
                continue

            # 检查内容是否有变化
            if os.path.exists(save_path):
                with open(save_path, "r", encoding="utf-8") as f:
                    existing_content = f.read()
                if existing_content == content:
                    continue
                logger.info(f"🔄 更新: {file_name}")
                total_updated += 1
            else:
                logger.info(f"✅ 新增: {file_name}")
                total_saved += 1

            with open(save_path, "w", encoding="utf-8") as f:
                f.write(content)
            time.sleep(0.5)  # 礼貌抓取

    logger.info(f"🎉 爬取完成！新增 {total_saved} 个，更新 {total_updated} 个，保存至 {RAW_DATA_DIR}/")


if __name__ == "__main__":
    setup_logging()
    crawl_github_sources()
