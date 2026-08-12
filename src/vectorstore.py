from __future__ import annotations

import logging
from collections.abc import Iterable

from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from config import (
    QDRANT_API_KEY,
    QDRANT_COLLECTION_NAME,
    QDRANT_TIMEOUT,
    QDRANT_URL,
)

logger = logging.getLogger(__name__)


_local_mode_cache = None
LOCAL_DB_PATH = "data/qdrant_storage_local"


def is_local_mode() -> bool:
    """判断是否应该以本地存储模式运行。"""
    global _local_mode_cache
    if _local_mode_cache is not None:
        return _local_mode_cache

    if QDRANT_URL.lower() == "local":
        _local_mode_cache = True
        return True

    try:
        # 用较短的超时时间探活
        temp_client = QdrantClient(
            url=QDRANT_URL,
            api_key=QDRANT_API_KEY or None,
            timeout=1.5,
        )
        temp_client.get_collections()
        _local_mode_cache = False
    except Exception as e:
        logger.warning(f"⚠️  无法连接到 Qdrant 服务器 ({QDRANT_URL}): {e}")
        logger.info(f"💡 自动切换到本地文件存储模式 ({LOCAL_DB_PATH})，无需 Docker！")
        _local_mode_cache = True

    return _local_mode_cache


def _raise_qdrant_error(action: str, error: Exception) -> None:
    raise ValueError(
        f"Qdrant 操作失败（{action}）：{error}\n"
        "若使用服务器模式，请先启动 Qdrant：docker compose up -d qdrant\n"
        "若使用本地文件模式，请检查对 data/ 目录是否具有读写权限。"
    ) from error


def get_qdrant_client() -> QdrantClient:
    """创建 Qdrant 客户端。"""
    if is_local_mode():
        return QdrantClient(path=LOCAL_DB_PATH)
    return QdrantClient(
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY or None,
        timeout=QDRANT_TIMEOUT,
    )


def create_vectorstore(documents: list[Document], embeddings) -> QdrantVectorStore:
    """将文档写入 Qdrant 并返回 LangChain vector store。"""
    try:
        if is_local_mode():
            return QdrantVectorStore.from_documents(
                documents=documents,
                embedding=embeddings,
                path=LOCAL_DB_PATH,
                collection_name=QDRANT_COLLECTION_NAME,
            )
        return QdrantVectorStore.from_documents(
            documents=documents,
            embedding=embeddings,
            url=QDRANT_URL,
            api_key=QDRANT_API_KEY or None,
            collection_name=QDRANT_COLLECTION_NAME,
            timeout=QDRANT_TIMEOUT,
        )
    except Exception as e:
        _raise_qdrant_error("写入向量", e)


def load_vectorstore(embeddings) -> QdrantVectorStore:
    """加载已有 Qdrant collection。"""
    try:
        if is_local_mode():
            return QdrantVectorStore.from_existing_collection(
                embedding=embeddings,
                path=LOCAL_DB_PATH,
                collection_name=QDRANT_COLLECTION_NAME,
            )
        return QdrantVectorStore.from_existing_collection(
            embedding=embeddings,
            url=QDRANT_URL,
            api_key=QDRANT_API_KEY or None,
            collection_name=QDRANT_COLLECTION_NAME,
            timeout=QDRANT_TIMEOUT,
        )
    except Exception as e:
        _raise_qdrant_error("加载 collection", e)


def delete_collection(
    client: QdrantClient | None = None,
    collection_name: str = QDRANT_COLLECTION_NAME,
) -> None:
    """删除已有 collection；不存在时静默跳过。"""
    qdrant = client or get_qdrant_client()
    try:
        if qdrant.collection_exists(collection_name):
            qdrant.delete_collection(collection_name)
    except Exception as e:
        _raise_qdrant_error("删除 collection", e)
    finally:
        if client is None:
            qdrant.close()


def delete_by_source(
    source: str,
    client: QdrantClient | None = None,
    collection_name: str = QDRANT_COLLECTION_NAME,
) -> None:
    """按 metadata.source 字段的值删除向量库中的所有相关向量。"""
    qdrant = client or get_qdrant_client()
    try:
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        if qdrant.collection_exists(collection_name):
            normalized_source = source.replace("\\", "/")
            qdrant.delete(
                collection_name=collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="metadata.source",
                            match=MatchValue(value=normalized_source),
                        )
                    ]
                )
            )
            logger.info(f"🗑️  已物理删除向量库中 source={normalized_source} 的所有向量。")
    except Exception as e:
        _raise_qdrant_error(f"按 source 删除向量 ({source})", e)
    finally:
        if client is None:
            qdrant.close()


def payload_to_document(payload: dict) -> Document:
    """把 Qdrant payload 转回 LangChain Document。"""
    return Document(
        page_content=payload.get("page_content", ""),
        metadata=payload.get("metadata") or {},
    )


def scroll_documents(
    client: QdrantClient | None = None,
    collection_name: str = QDRANT_COLLECTION_NAME,
    batch_size: int = 256,
) -> list[Document]:
    """滚动读取 collection 中的全部文档。"""
    qdrant = client or get_qdrant_client()
    docs: list[Document] = []
    offset = None

    try:
        while True:
            points, offset = qdrant.scroll(
                collection_name=collection_name,
                limit=batch_size,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            docs.extend(payload_to_document(point.payload or {}) for point in points)
            if offset is None:
                break
    except Exception as e:
        _raise_qdrant_error("读取文档", e)

    return [doc for doc in docs if doc.page_content]


def list_categories(
    documents: Iterable[Document] | None = None,
    client: QdrantClient | None = None,
) -> list[str]:
    """返回 collection 中所有分类标签。"""
    docs = list(documents) if documents is not None else scroll_documents(client=client)
    categories = {
        doc.metadata.get("category")
        for doc in docs
        if doc.metadata.get("category")
    }
    return sorted(categories)
