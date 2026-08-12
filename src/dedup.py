"""
dedup.py — 文档分块内容去重模块
基于片段内容计算 hash 指纹，避免重复片段写入向量库
"""

import hashlib
import logging
from langchain_core.documents import Document

logger = logging.getLogger(__name__)


def compute_chunk_hash(text: str) -> str:
    """
    计算文本片段的归一化 SHA-256 哈希值前 16 位
    """
    # 归一化空白符和大小写，保证略微差异不引起哈希变化
    normalized = " ".join(text.strip().lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def deduplicate_chunks(chunks: list[Document]) -> list[Document]:
    """
    过滤掉传入 chunks 列表中的内容重复项
    并在 metadata 中注入 chunk_hash 字段
    """
    seen_hashes = set()
    unique_chunks = []
    
    for chunk in chunks:
        h = compute_chunk_hash(chunk.page_content)
        if h not in seen_hashes:
            seen_hashes.add(h)
            chunk.metadata["chunk_hash"] = h
            unique_chunks.append(chunk)
            
    logger.info(f"🧹 文本排重：输入分块数 {len(chunks)}，去重后保留 {len(unique_chunks)} 个唯一片段")
    return unique_chunks
