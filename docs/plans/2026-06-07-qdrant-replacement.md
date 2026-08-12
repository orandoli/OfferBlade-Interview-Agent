# Qdrant Replacement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Chroma with Qdrant as the project's only vector database.

**Architecture:** Add a focused `src/vectorstore.py` module that owns Qdrant connection, collection deletion, document scrolling, category listing, and LangChain vector store creation. Update ingestion and QA chain code to call this module while keeping the existing RAG flow, BM25 fusion, reranker, CLI, and FastAPI routes stable.

**Tech Stack:** Python 3.12, LangChain, `langchain-qdrant`, `qdrant-client`, Qdrant Docker service, unittest.

---

## File Map

- Create `src/vectorstore.py`: Qdrant helper boundary for create/load/delete/scroll/list operations.
- Create `tests/test_vectorstore.py`: unit tests for helper behavior that does not require a running Qdrant service.
- Modify `config.py`: replace Chroma settings with Qdrant settings.
- Modify `src/ingest.py`: write and load Qdrant vector stores.
- Modify `src/chain.py`: load Qdrant vector store, build BM25 from Qdrant scroll, and list categories through helper.
- Modify `requirements.txt`: add `qdrant-client` and `langchain-qdrant`.
- Modify `.env.example`: document Qdrant variables.
- Create `docker-compose.yml`: local Qdrant service with persistent storage.

## Task 1: Add Failing Tests for Qdrant Helper

**Files:**
- Create: `tests/test_vectorstore.py`
- Later create: `src/vectorstore.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_vectorstore.py`:

```python
import unittest
from unittest.mock import Mock, patch

from langchain_core.documents import Document


class VectorstoreHelperTests(unittest.TestCase):
    def test_payload_to_document_preserves_content_and_metadata(self):
        from src.vectorstore import payload_to_document

        payload = {
            "page_content": "B+ tree interview notes",
            "metadata": {"source": "mysql.md", "category": "database"},
        }

        doc = payload_to_document(payload)

        self.assertIsInstance(doc, Document)
        self.assertEqual(doc.page_content, "B+ tree interview notes")
        self.assertEqual(doc.metadata["source"], "mysql.md")
        self.assertEqual(doc.metadata["category"], "database")

    def test_list_categories_sorts_unique_non_empty_categories(self):
        from src.vectorstore import list_categories

        docs = [
            Document(page_content="a", metadata={"category": "Java"}),
            Document(page_content="b", metadata={"category": "数据库"}),
            Document(page_content="c", metadata={"category": "Java"}),
            Document(page_content="d", metadata={}),
        ]

        with patch("src.vectorstore.scroll_documents", return_value=docs):
            self.assertEqual(list_categories(), ["Java", "数据库"])

    def test_delete_collection_ignores_missing_collection(self):
        from src.vectorstore import delete_collection

        client = Mock()
        client.collection_exists.return_value = False

        delete_collection(client=client, collection_name="interview_knowledge")

        client.delete_collection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
python -m unittest tests.test_vectorstore -v
```

Expected: FAIL or ERROR because `src.vectorstore` does not exist yet.

## Task 2: Implement Qdrant Helper

**Files:**
- Create: `src/vectorstore.py`
- Modify: `config.py`

- [ ] **Step 1: Add Qdrant config**

In `config.py`, replace Chroma constants with:

```python
# ===== Qdrant 向量数据库 =====
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")
QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "interview_knowledge")
QDRANT_TIMEOUT = float(os.getenv("QDRANT_TIMEOUT", "60"))
```

- [ ] **Step 2: Implement helper module**

Create `src/vectorstore.py`:

```python
from __future__ import annotations

from typing import Iterable

from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from config import (
    QDRANT_API_KEY,
    QDRANT_COLLECTION_NAME,
    QDRANT_TIMEOUT,
    QDRANT_URL,
)


def get_qdrant_client() -> QdrantClient:
    return QdrantClient(
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY or None,
        timeout=QDRANT_TIMEOUT,
    )


def create_vectorstore(documents: list[Document], embeddings) -> QdrantVectorStore:
    return QdrantVectorStore.from_documents(
        documents=documents,
        embedding=embeddings,
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY or None,
        collection_name=QDRANT_COLLECTION_NAME,
        timeout=QDRANT_TIMEOUT,
    )


def load_vectorstore(embeddings) -> QdrantVectorStore:
    return QdrantVectorStore.from_existing_collection(
        embedding=embeddings,
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY or None,
        collection_name=QDRANT_COLLECTION_NAME,
        timeout=QDRANT_TIMEOUT,
    )


def delete_collection(
    client: QdrantClient | None = None,
    collection_name: str = QDRANT_COLLECTION_NAME,
) -> None:
    qdrant = client or get_qdrant_client()
    if qdrant.collection_exists(collection_name):
        qdrant.delete_collection(collection_name)


def payload_to_document(payload: dict) -> Document:
    return Document(
        page_content=payload.get("page_content", ""),
        metadata=payload.get("metadata") or {},
    )


def scroll_documents(
    client: QdrantClient | None = None,
    collection_name: str = QDRANT_COLLECTION_NAME,
    batch_size: int = 256,
) -> list[Document]:
    qdrant = client or get_qdrant_client()
    docs: list[Document] = []
    offset = None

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

    return [doc for doc in docs if doc.page_content]


def list_categories(documents: Iterable[Document] | None = None) -> list[str]:
    docs = list(documents) if documents is not None else scroll_documents()
    categories = {
        doc.metadata.get("category")
        for doc in docs
        if doc.metadata.get("category")
    }
    return sorted(categories)
```

- [ ] **Step 3: Run tests and verify GREEN**

Run:

```powershell
python -m unittest tests.test_vectorstore -v
```

Expected: PASS.

## Task 3: Replace Chroma in Ingestion

**Files:**
- Modify: `src/ingest.py`

- [ ] **Step 1: Update imports**

Remove Chroma import and Chroma config imports. Add:

```python
from config import QDRANT_COLLECTION_NAME
from src.vectorstore import create_vectorstore, delete_collection, load_vectorstore as load_qdrant_vectorstore
```

- [ ] **Step 2: Replace `build_vectorstore`**

Use:

```python
def build_vectorstore(chunks, embeddings):
    """将分块向量化并存入 Qdrant"""
    print(f"🔢 向量化并写入 Qdrant → collection: {QDRANT_COLLECTION_NAME}")
    vectorstore = create_vectorstore(chunks, embeddings)
    count = vectorstore.client.count(collection_name=QDRANT_COLLECTION_NAME).count
    print(f"✅ 向量库构建完成！共 {count} 条记录")
    return vectorstore
```

- [ ] **Step 3: Replace `load_vectorstore`**

Use:

```python
def load_vectorstore(embeddings):
    """加载已有的 Qdrant 向量库"""
    return load_qdrant_vectorstore(embeddings)
```

- [ ] **Step 4: Replace rebuild deletion**

In `run_ingest(rebuild=True)`, replace `shutil.rmtree(CHROMA_PERSIST_DIR)` with:

```python
delete_collection()
print("🗑️  已清空旧 Qdrant collection")
```

- [ ] **Step 5: Replace incremental append vectorstore construction**

Use:

```python
vectorstore = load_vectorstore(embeddings)
vectorstore.add_documents(chunks)
count = vectorstore.client.count(collection_name=QDRANT_COLLECTION_NAME).count
print(f"✅ 增量更新完成！向量库现有 {count} 条记录")
```

## Task 4: Replace Chroma in QA Chain

**Files:**
- Modify: `src/chain.py`

- [ ] **Step 1: Update imports**

Remove:

```python
from langchain_community.vectorstores import Chroma
```

Remove Chroma config imports and add:

```python
from langchain_qdrant import QdrantVectorStore
from qdrant_client.models import FieldCondition, Filter, MatchValue
from config import QDRANT_COLLECTION_NAME
from src.vectorstore import list_categories as list_qdrant_categories
from src.vectorstore import load_vectorstore, scroll_documents
```

- [ ] **Step 2: Replace `get_categories`**

Use:

```python
def get_categories(vectorstore=None) -> list[str]:
    """从 Qdrant 中获取所有知识库分类标签"""
    try:
        return list_qdrant_categories()
    except Exception:
        return []
```

- [ ] **Step 3: Replace vectorstore creation in `build_chain`**

Use:

```python
vectorstore = load_vectorstore(embeddings)
```

- [ ] **Step 4: Replace BM25 source loading**

Use:

```python
all_docs = scroll_documents()
components["bm25_retriever"] = BM25Retriever(all_docs)
```

- [ ] **Step 5: Replace category search filter**

Use:

```python
qdrant_filter = Filter(
    must=[
        FieldCondition(
            key="metadata.category",
            match=MatchValue(value=category),
        )
    ]
)
vector_docs = components["vectorstore"].similarity_search(
    rewritten,
    k=RETRIEVER_COARSE_K,
    filter=qdrant_filter,
)
```

## Task 5: Add Runtime Files and Dependency Updates

**Files:**
- Modify: `requirements.txt`
- Modify: `.env.example`
- Create: `docker-compose.yml`

- [ ] **Step 1: Add dependencies**

Append to `requirements.txt`:

```text
qdrant-client>=1.12.0
langchain-qdrant>=0.2.0
```

- [ ] **Step 2: Add Qdrant environment example**

Append to `.env.example`:

```text
# ================================
# Qdrant
# ================================
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=
QDRANT_COLLECTION_NAME=interview_knowledge
QDRANT_TIMEOUT=60
```

- [ ] **Step 3: Add Docker Compose**

Create `docker-compose.yml`:

```yaml
services:
  qdrant:
    image: qdrant/qdrant:latest
    container_name: interview-agent-qdrant
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - ./data/qdrant_storage:/qdrant/storage
```

## Task 6: Verify Migration

**Files:**
- Inspect all modified files.

- [ ] **Step 1: Install new dependencies if missing**

Run:

```powershell
python -m pip install -r requirements.txt
```

Expected: `qdrant-client` and `langchain-qdrant` are available.

- [ ] **Step 2: Run unit tests**

Run:

```powershell
python -m unittest tests.test_vectorstore -v
```

Expected: PASS.

- [ ] **Step 3: Run syntax check**

Run:

```powershell
python -m compileall main.py config.py src tests
```

Expected: all files compile.

- [ ] **Step 4: Run CLI smoke test**

Run:

```powershell
python main.py --help
```

Expected: help text prints normally.

- [ ] **Step 5: Check Qdrant if Docker is running**

Run:

```powershell
docker compose up -d qdrant
```

Then:

```powershell
python - <<'PY'
from src.vectorstore import get_qdrant_client
client = get_qdrant_client()
print(client.get_collections())
PY
```

Expected: Qdrant responds with collection information. If Docker is unavailable, report that runtime Qdrant verification was skipped.

## Self-Review Notes

- The plan covers config, helper boundary, ingestion, QA chain, dependencies, Docker, and verification from the approved spec.
- There is no Chroma fallback in the plan.
- Existing FastAPI routes remain unchanged.
- Runtime Qdrant checks are conditional on Docker availability.
- Commit steps are omitted because this directory is not a git repository.
