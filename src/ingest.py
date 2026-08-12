"""
ingest.py — 知识库构建
流程：读取 Markdown → 文本分块 → Embedding 向量化 → 存入 Qdrant
"""

import os
import sys
import json
import hashlib
import logging
from src.logger import setup_logging
from langchain_community.document_loaders import DirectoryLoader, TextLoader

logger = logging.getLogger(__name__)

from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import (
    RAW_DATA_DIR,
    QDRANT_COLLECTION_NAME,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    EMBEDDING_PROVIDER,
    EMBEDDING_MODEL_LOCAL,
    EMBEDDING_API_KEY,
    EMBEDDING_BASE_URL,
    EMBEDDING_MODEL_API,
)
from src.vectorstore import (
    create_vectorstore,
    delete_collection,
    get_qdrant_client,
    load_vectorstore as load_qdrant_vectorstore,
    LOCAL_DB_PATH,
)
from src.utils import SUPPORTED_EXTENSIONS


def get_embeddings():
    """根据配置返回 Embedding 模型（启用本地文件缓存）"""
    if EMBEDDING_PROVIDER == "local":
        from langchain_community.embeddings import HuggingFaceEmbeddings
        logger.info("📦 使用本地 BGE Embedding 模型（首次运行会自动下载约 200MB）")
        underlying_embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_LOCAL,
            encode_kwargs={"normalize_embeddings": True},
        )
        namespace = EMBEDDING_MODEL_LOCAL
    elif EMBEDDING_PROVIDER == "api":
        from langchain_openai import OpenAIEmbeddings
        if not EMBEDDING_API_KEY:
            raise ValueError(
                "❌ 未找到 EMBEDDING_API_KEY\n"
                "请在 .env 中填入 Embedding API Key（SiliconFlow 或 OpenAI）"
            )
        if any(ord(c) > 127 for c in EMBEDDING_API_KEY):
            raise ValueError(
                f"❌ 无效的 EMBEDDING_API_KEY: \"{EMBEDDING_API_KEY}\"\n"
                "检测到您的 API Key 中包含非 ASCII 字符或中文占位符。请在 .env 文件中填入您在 SiliconFlow 或 OpenAI 申请的真实 API Key！"
            )
        logger.info(f"🌐 使用 API Embedding: {EMBEDDING_MODEL_API} @ {EMBEDDING_BASE_URL}")
        underlying_embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL_API,
            api_key=EMBEDDING_API_KEY,
            base_url=EMBEDDING_BASE_URL,
            check_embedding_ctx_length=False,
            chunk_size=10,
        )
        namespace = EMBEDDING_MODEL_API
    else:
        raise ValueError(f"未知的 EMBEDDING_PROVIDER: {EMBEDDING_PROVIDER}，可选 local 或 api")

    # 使用本地文件缓存以节省 API 费用并加速重建
    from langchain_classic.storage import LocalFileStore
    from langchain_classic.embeddings import CacheBackedEmbeddings

    cache_dir = "data/embedding_cache"
    os.makedirs(cache_dir, exist_ok=True)
    store = LocalFileStore(cache_dir)

    logger.info(f"💾 启用本地 Embedding 缓存于 {cache_dir} (命名空间: {namespace})")
    return CacheBackedEmbeddings.from_bytes_store(
        underlying_embeddings,
        store,
        namespace=namespace,
    )


def load_documents(data_dir: str = RAW_DATA_DIR):
    """从目录递归加载所有支持的多格式文件，并自动设定分类标签"""
    if not os.path.exists(data_dir) or not os.listdir(data_dir):
        raise FileNotFoundError(
            f"知识库目录为空: {data_dir}\n"
            "请先配置文档或通过上传功能添加文档"
        )

    from src.doc_loader import load_directory
    all_docs = load_directory(data_dir)

    if not all_docs:
        raise FileNotFoundError(
            f"知识库目录中没有找到支持的文档文件: {data_dir}\n"
            "支持格式: .md, .txt, .pdf, .docx, .pptx, .html"
        )

    logger.info(f"📄 共加载了 {len(all_docs)} 个文档片段")
    return all_docs


def split_documents(docs):
    """
    实现父子分块策略：
    - 将文档使用 StructureAwareSplitter 划分为 Parent 大分块（1000 字符，重叠 100）
    - 再次使用 StructureAwareSplitter 划分为 Child 小分块（250 字符，重叠 25）
    - 将 Child 块通过字符定位与其所属的 Parent 块绑定，并将 Parent 块内容存入 Child 块的元数据 `metadata["parent_content"]`
    - 最终仅将包含 `parent_content` 的 Child 小分块写入向量数据库，保证精确检索但返回完整上下文。
    """
    from src.semantic_splitter import StructureAwareSplitter
    
    parent_splitter = StructureAwareSplitter(chunk_size=1000, chunk_overlap=100)
    child_splitter = StructureAwareSplitter(chunk_size=250, chunk_overlap=25)
    
    logger.info("✂️ 正在进行父子层级分块分割...")
    
    # 1. 独立对每个加载的文档块生成 Parent
    parent_chunks = parent_splitter.split_documents(docs)
    
    # 2. 独立对每个加载的文档块生成 Child
    child_chunks = child_splitter.split_documents(docs)
    
    # 3. 将 Child 映射到 Parent
    # 我们基于 source 对 Parent 进行归组以加快检索匹配速度
    parent_by_source = {}
    for p in parent_chunks:
        src = p.metadata.get("source", "")
        if src not in parent_by_source:
            parent_by_source[src] = []
        parent_by_source[src].append(p)
        
    final_child_chunks = []
    mapped_count = 0
    
    for child in child_chunks:
        src = child.metadata.get("source", "")
        child_text = child.page_content.strip()
        if not child_text:
            continue
            
        parent_candidates = parent_by_source.get(src, [])
        matched_parent = None
        
        # 寻找包含该 child 内容的首个 parent
        for p in parent_candidates:
            if child_text in p.page_content:
                matched_parent = p
                break
                
        # 兜底：如果因为 overlap 特性或边界切分未能精确字面包含，退而使用第一个 parent 或原内容
        if matched_parent:
            child.metadata["parent_content"] = matched_parent.page_content
            mapped_count += 1
        else:
            # 尝试最长前缀或退而使用原内容
            child.metadata["parent_content"] = child.page_content
            
        final_child_chunks.append(child)
        
    logger.info(f"✂️  父子分块完成！生成 Parent 块: {len(parent_chunks)}，Child 块: {len(final_child_chunks)} (成功关联匹配: {mapped_count}/{len(final_child_chunks)})")
    return final_child_chunks


def retry_on_rate_limit(max_retries=12, initial_delay=15):
    """重试装饰器，捕获 RateLimitError 并延迟重试，解决免费 API 100 RPM 限制问题"""
    import time
    def decorator(func):
        def wrapper(*args, **kwargs):
            delay = initial_delay
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    err_msg = str(e)
                    is_rate_limit = "429" in err_msg or "RateLimit" in err_msg or "rate limit" in err_msg
                    if is_rate_limit and attempt < max_retries - 1:
                        logger.warning(f"  ⚠️  触发 API 速率限制 (429)，将在 {delay} 秒后重试... (第 {attempt + 1} 次重试)")
                        time.sleep(delay)
                        delay = min(60, delay * 2)  # 指数退避，最大延迟 60 秒
                    else:
                        raise e
        return wrapper
    return decorator


def build_vectorstore(chunks, embeddings):
    """将分块向量化并存入 Qdrant"""
    logger.info(f"🔢 向量化并写入 Qdrant → collection: {QDRANT_COLLECTION_NAME}")
    if not chunks:
        raise ValueError("没有需要向量化的文档分块")
        
    # 用第一个小分批初始化集合
    first_batch_size = min(50, len(chunks))
    first_batch = chunks[:first_batch_size]
    remaining = chunks[first_batch_size:]
    
    logger.info(f"  🔢 正在初始化向量库并写入首批分块 [0/{len(chunks)}] ...")
    
    @retry_on_rate_limit(max_retries=12, initial_delay=15)
    def safe_create(b):
        return create_vectorstore(b, embeddings)
        
    vectorstore = safe_create(first_batch)
    
    if remaining:
        import time
        batch_size = 80
        total = len(remaining)
        for i in range(0, total, batch_size):
            batch = remaining[i : i + batch_size]
            current_progress = first_batch_size + i
            logger.info(f"  🔢 正在写入分块 [{current_progress}/{len(chunks)}] ...")
            
            @retry_on_rate_limit(max_retries=12, initial_delay=15)
            def safe_add(b):
                vectorstore.add_documents(b)
                
            safe_add(batch)
            time.sleep(1.0)
            
    count = vectorstore.client.count(collection_name=QDRANT_COLLECTION_NAME).count
    logger.info(f"✅ 向量库构建完成！共 {count} 条记录")
    return vectorstore


def load_vectorstore(embeddings):
    """加载已有的 Qdrant 向量库"""
    return load_qdrant_vectorstore(embeddings)


# ===== 增量更新支持 =====

INGEST_LOG_PATH = os.path.join(os.path.dirname(RAW_DATA_DIR), "ingest_log.json")


def _file_hash(filepath: str) -> str:
    """计算文件 MD5 哈希（用于检测文件变化）"""
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_ingest_log() -> dict:
    """加载入库记录（已入库文件的 hash 映射）"""
    if os.path.exists(INGEST_LOG_PATH):
        try:
            with open(INGEST_LOG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def _save_ingest_log(log: dict):
    """保存入库记录"""
    os.makedirs(os.path.dirname(INGEST_LOG_PATH), exist_ok=True)
    with open(INGEST_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def load_new_documents(data_dir: str = RAW_DATA_DIR) -> tuple[list, dict]:
    """
    增量加载：只加载新增或修改过的多格式文件（.md, .txt, .pdf, .docx, .pptx, .html）

    Returns:
        (new_docs, updated_log): 新文档列表 和 更新后的入库记录
    """
    if not os.path.exists(data_dir) or not os.listdir(data_dir):
        raise FileNotFoundError(
            f"知识库目录为空: {data_dir}\n"
            "请配置文档或使用上传功能添加文档"
        )

    ingest_log = _load_ingest_log()
    new_docs = []
    updated_log = dict(ingest_log)  # 复制一份
    skipped = 0

    # 遍历所有子目录
    for entry in sorted(os.listdir(data_dir)):
        sub_dir = os.path.join(data_dir, entry)
        if not os.path.isdir(sub_dir):
            continue
        category = entry

        for root, _, files in os.walk(sub_dir):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext not in SUPPORTED_EXTENSIONS:
                    continue
                filepath = os.path.join(root, fname)
                # 统一正斜杠 relative path
                file_key = os.path.relpath(filepath, data_dir).replace("\\", "/")
                current_hash = _file_hash(filepath)

                # 检查是否已入库且未修改
                if file_key in ingest_log and ingest_log[file_key] == current_hash:
                    skipped += 1
                    continue

                # 新文件或已修改，加载它
                try:
                    from src.doc_loader import load_file
                    docs = load_file(filepath, category)
                    new_docs.extend(docs)
                    updated_log[file_key] = current_hash
                    logger.info(f"  📥 新增/更新: [{category}] {fname}")
                except Exception as e:
                    logger.error(f"  ⚠️  加载失败: {filepath}: {e}")

    # 根目录下的文件
    for fname in os.listdir(data_dir):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            continue
        filepath = os.path.join(data_dir, fname)
        if not os.path.isfile(filepath):
            continue
        file_key = fname.replace("\\", "/")
        current_hash = _file_hash(filepath)

        if file_key in ingest_log and ingest_log[file_key] == current_hash:
            skipped += 1
            continue

        try:
            from src.doc_loader import load_file
            docs = load_file(filepath, "其他")
            new_docs.extend(docs)
            updated_log[file_key] = current_hash
            logger.info(f"  📥 新增/更新: [其他] {fname}")
        except Exception as e:
            logger.error(f"  ⚠️  加载失败: {filepath}: {e}")

    logger.info(f"📊 增量检查: 跳过 {skipped} 个未变化文件，发现 {len(new_docs)} 个新增/更新文档片段")
    return new_docs, updated_log


def run_ingest(rebuild: bool = False):
    """
    知识库构建入口
    
    Args:
        rebuild: True=全量重建（清空后重新入库）, False=增量更新（只处理新增/修改文件）
    """
    logger.info("=" * 50)
    mode = "全量重建" if rebuild else "增量更新"
    logger.info(f"🚀 开始构建知识库向量索引（{mode}模式）")
    logger.info("=" * 50)

    embeddings = get_embeddings()

    if rebuild:
        # 全量重建：清空旧数据，重新入库
        delete_collection()
        logger.info("🗑️  已清空旧 Qdrant collection")
        
        # 物理清理本地 Qdrant 存储目录，避免旧向量维度影响
        import shutil
        if os.path.exists(LOCAL_DB_PATH):
            try:
                shutil.rmtree(LOCAL_DB_PATH)
                logger.info("🗑️  已物理清空本地 Qdrant 数据库目录")
            except Exception as e:
                logger.warning(f"  ⚠️  物理清空本地 Qdrant 目录失败: {e}")

        if os.path.exists(INGEST_LOG_PATH):
            os.remove(INGEST_LOG_PATH)
            logger.info("🗑️  已清空入库记录")

        docs = load_documents()
        chunks = split_documents(docs)
        
        # 分块排重
        from src.dedup import deduplicate_chunks
        chunks = deduplicate_chunks(chunks)
        
        vectorstore = build_vectorstore(chunks, embeddings)
        vectorstore.client.close()

        # 建立入库记录
        log = {}
        for root, _, files in os.walk(RAW_DATA_DIR):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    filepath = os.path.join(root, fname)
                    file_key = os.path.relpath(filepath, RAW_DATA_DIR).replace("\\", "/")
                    log[file_key] = _file_hash(filepath)
        _save_ingest_log(log)

    else:
        # 增量更新：只处理新增/修改的文件
        new_docs, updated_log = load_new_documents()

        if not new_docs:
            logger.info("✅ 没有新增或修改的文档，知识库已是最新。")
            return

        # 清除受影响文件的旧向量，防止重复/残留
        modified_sources = set(doc.metadata.get("source") for doc in new_docs if doc.metadata.get("source"))
        if modified_sources:
            logger.info(f"🧹 正在清理 {len(modified_sources)} 个受影响文件的旧向量...")
            from src.vectorstore import delete_by_source
            client = get_qdrant_client()
            try:
                for src in modified_sources:
                    delete_by_source(src, client=client)
            except Exception as e:
                logger.warning(f"  ⚠️  清理旧向量失败: {e}")
            finally:
                client.close()

        chunks = split_documents(new_docs)
        
        # 分块排重
        from src.dedup import deduplicate_chunks
        chunks = deduplicate_chunks(chunks)

        # 追加到已有向量库
        logger.info("🔢 向量化新增片段并追加到 Qdrant...")
        client = get_qdrant_client()
        try:
            exists = client.collection_exists(QDRANT_COLLECTION_NAME)
        finally:
            client.close()

        if exists:
            vectorstore = load_vectorstore(embeddings)
            import time
            batch_size = 80
            total = len(chunks)
            for i in range(0, total, batch_size):
                batch = chunks[i : i + batch_size]
                logger.info(f"  🔢 正在增量写入分块 [{i}/{total}] ...")
                
                @retry_on_rate_limit(max_retries=12, initial_delay=15)
                def safe_add(b):
                    vectorstore.add_documents(b)
                    
                safe_add(batch)
                time.sleep(1.0)
        else:
            vectorstore = build_vectorstore(chunks, embeddings)
            
        count = vectorstore.client.count(collection_name=QDRANT_COLLECTION_NAME).count
        vectorstore.client.close()
        logger.info(f"✅ 增量更新完成！向量库现有 {count} 条记录")

        # 更新入库记录
        _save_ingest_log(updated_log)

    logger.info(f"📋 入库记录已保存: {INGEST_LOG_PATH}")

    # 清除 BM25 索引缓存，下次启动时会重建
    from src.hybrid_retriever import invalidate_bm25_cache
    invalidate_bm25_cache()

    logger.info("🎉 知识库索引构建完成！可以开始问答了。")



if __name__ == "__main__":
    setup_logging()
    import argparse
    parser = argparse.ArgumentParser(description="知识库向量化")
    parser.add_argument("--rebuild", action="store_true", help="全量重建（清空后重新入库）")
    args = parser.parse_args()
    run_ingest(rebuild=args.rebuild)
