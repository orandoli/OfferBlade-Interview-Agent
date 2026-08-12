"""
reranker.py — Reranker 重排序模块
将粗检索的候选文档用 Cross-Encoder 精排，取 Top N
支持 API（SiliconFlow 等）和本地模型两种方式
"""

import logging
import requests as http_requests
from langchain_core.documents import Document
from config import (
    RERANKER_PROVIDER,
    RERANKER_MODEL,
    RERANKER_API_KEY,
    RERANKER_BASE_URL,
    RERANKER_TOP_N,
)

logger = logging.getLogger(__name__)

# 本地 Reranker 模型缓存（单例）
_local_reranker_model = None


def _get_local_reranker_model():
    """获取本地 Reranker 模型（懒加载，单例缓存）"""
    global _local_reranker_model
    if _local_reranker_model is None:
        from sentence_transformers import CrossEncoder
        logger.info(f"  📦 加载本地 Reranker 模型: {RERANKER_MODEL}")
        _local_reranker_model = CrossEncoder(RERANKER_MODEL)
    return _local_reranker_model


def rerank_documents(query: str, documents: list[Document], top_n: int = None) -> list[Document]:
    """
    对检索到的文档进行重排序
    
    Args:
        query: 用户问题
        documents: 粗检索返回的文档列表
        top_n: 精排后返回的文档数，默认使用配置值
    
    Returns:
        重排序后的 Top N 文档列表
    """
    if top_n is None:
        top_n = RERANKER_TOP_N

    if not documents:
        return []

    if RERANKER_PROVIDER == "none":
        # 不使用 Reranker，直接截取前 N 条
        logger.info("  ⏭  Reranker 已禁用，使用原始排序")
        return documents[:top_n]

    if RERANKER_PROVIDER == "api":
        return _rerank_via_api(query, documents, top_n)
    elif RERANKER_PROVIDER == "local":
        return _rerank_via_local(query, documents, top_n)
    else:
        logger.warning(f"  ⚠️  未知 RERANKER_PROVIDER: {RERANKER_PROVIDER}，跳过重排序")
        return documents[:top_n]


def _rerank_via_api(query: str, documents: list[Document], top_n: int) -> list[Document]:
    """通过 SiliconFlow / Jina 等 API 进行重排序"""
    if not RERANKER_API_KEY:
        logger.warning("  ⚠️  未配置 RERANKER_API_KEY，跳过重排序")
        return documents[:top_n]

    url = f"{RERANKER_BASE_URL}/rerank"
    headers = {
        "Authorization": f"Bearer {RERANKER_API_KEY}",
        "Content-Type": "application/json",
    }

    # 构建请求体
    payload = {
        "model": RERANKER_MODEL,
        "query": query,
        "documents": [doc.page_content for doc in documents],
        "top_n": top_n,
        "return_documents": False,  # 只返回索引和分数，节省带宽
    }

    try:
        resp = http_requests.post(url, json=payload, headers=headers, timeout=30)
        resp.raise_for_status()
        result = resp.json()

        # 按 Reranker 返回的排序重建文档列表
        reranked_docs = []
        for item in result.get("results", []):
            idx = item["index"]
            score = item.get("relevance_score", 0)
            doc = documents[idx]
            # 把 reranker 分数写入 metadata 方便调试
            doc.metadata["reranker_score"] = round(score, 4)
            reranked_docs.append(doc)

        logger.info(f"  🔄 Reranker 精排完成：{len(documents)} → {len(reranked_docs)} 条")
        return reranked_docs

    except Exception as e:
        logger.warning(f"  ⚠️  Reranker API 调用失败: {e}，使用原始排序")
        return documents[:top_n]


def _rerank_via_local(query: str, documents: list[Document], top_n: int) -> list[Document]:
    """使用本地 Cross-Encoder 模型重排序"""
    try:
        model = _get_local_reranker_model()
    except ImportError:
        logger.warning("  ⚠️  未安装 sentence-transformers，跳过重排序")
        return documents[:top_n]
    except Exception as e:
        logger.warning(f"  ⚠️  加载本地 Reranker 模型失败: {e}，跳过重排序")
        return documents[:top_n]

    # 构建 (query, document) 对
    pairs = [(query, doc.page_content) for doc in documents]
    scores = model.predict(pairs)

    # 按分数降序排列
    scored_docs = sorted(
        zip(documents, scores),
        key=lambda x: x[1],
        reverse=True,
    )

    reranked_docs = []
    for doc, score in scored_docs[:top_n]:
        doc.metadata["reranker_score"] = round(float(score), 4)
        reranked_docs.append(doc)

    logger.info(f"  🔄 Reranker 精排完成：{len(documents)} → {len(reranked_docs)} 条")
    return reranked_docs
