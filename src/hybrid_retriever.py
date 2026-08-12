"""
hybrid_retriever.py — 混合检索模块
将向量语义检索与 BM25 关键词检索结合，互补短板

向量检索：擅长语义理解（"同义词"也能找到）
BM25检索：擅长精确关键词匹配（"B+树"、"ThreadLocal"）
混合：两者加权合并，覆盖更全面
"""

import os
import hashlib
import logging
import jieba
from rank_bm25 import BM25Okapi
from langchain_core.documents import Document
from config import (
    HYBRID_VECTOR_WEIGHT,
    HYBRID_BM25_WEIGHT,
    RETRIEVER_COARSE_K,
)

# BM25 索引缓存路径
BM25_CACHE_DIR = "data/bm25_cache"
BM25_CACHE_FILE = os.path.join(BM25_CACHE_DIR, "bm25_index.pkl")

logger = logging.getLogger(__name__)

# 计算机/面试常见技术专有词典，防止被 jieba 分词切碎而降低 BM25 检索效果
TECH_WORDS = [
    # 虚拟机与语言基础
    "JVM", "GC", "OOM", "ThreadLocal", "ThreadPool", "Synchronized", "ReentrantLock", "AQS", "CAS", "IOC", "AOP", "Spring", "SpringBoot", "MyBatis",
    # 数据存储
    "B+树", "B+ Tree", "B树", "B-Tree", "红黑树", "MySQL", "Redis", "Memcached", "MongoDB", "RDB", "AOF", "MVCC", "聚簇索引", "非聚簇索引", "最左匹配",
    # 操作系统与网络
    "TCP", "UDP", "HTTP", "HTTPS", "HTTP/2", "HTTP/3", "TLS", "SSL", "epoll", "select", "poll", "多路复用", "三次握手", "四次挥手",
    # 中间件与微服务
    "Kafka", "RocketMQ", "RabbitMQ", "ActiveMQ", "ZooKeeper", "Eureka", "Nacos", "Sentinel", "Hystrix", "Feign", "削峰", "解耦",
    # 常用技术栈与语言
    "Golang", "C++", "Java", "Python", "JavaScript", "TypeScript", "React", "Vue", "FastAPI", "Docker", "Kubernetes", "K8s"
]

for _w in TECH_WORDS:
    jieba.add_word(_w)
    # 添加常见的无连字符/空格变体
    if "-" in _w:
        jieba.add_word(_w.replace("-", ""))
    elif " " in _w:
        jieba.add_word(_w.replace(" ", ""))


class BM25Retriever:
    """
    基于 BM25 算法的中文关键词检索器
    使用 jieba 分词，支持中文精确匹配
    支持磁盘缓存以加速启动
    """

    def __init__(self, documents: list[Document], use_cache: bool = True):
        """
        初始化 BM25 索引

        Args:
            documents: 所有知识库文档（与向量库相同的文档集）
            use_cache: 是否使用磁盘缓存
        """
        self.documents = documents

        # 尝试从缓存加载
        if use_cache and self._load_cache(documents):
            return

        # 使用 jieba 对每个文档分词
        self.tokenized_docs = [
            list(jieba.cut(doc.page_content)) for doc in documents
        ]

        # 构建 BM25 索引
        self.bm25 = BM25Okapi(self.tokenized_docs)
        logger.info(f"  📊 BM25 索引构建完成，共 {len(documents)} 个文档")

        # 保存缓存
        if use_cache:
            self._save_cache()

    def _load_cache(self, documents: list[Document]) -> bool:
        """从磁盘缓存加载 BM25 索引"""
        import pickle
        if not os.path.exists(BM25_CACHE_FILE):
            return False

        try:
            with open(BM25_CACHE_FILE, "rb") as f:
                cache_data = pickle.load(f)

            # 验证缓存是否匹配（检查文档数量和第一个文档内容的确定性哈希）
            cached_doc_count = cache_data.get("doc_count", 0)
            cached_first_doc = cache_data.get("first_doc_hash", "")
            current_first_doc = hashlib.sha256(documents[0].page_content.encode("utf-8")).hexdigest() if documents else ""

            if cached_doc_count != len(documents) or cached_first_doc != current_first_doc:
                logger.info("  📦 BM25 缓存已过期，将重新构建")
                return False

            self.tokenized_docs = cache_data["tokenized_docs"]
            self.bm25 = BM25Okapi(self.tokenized_docs)
            logger.info(f"  📦 从缓存加载 BM25 索引，共 {len(documents)} 个文档")
            return True
        except Exception as e:
            logger.warning(f"  ⚠️  加载 BM25 缓存失败: {e}")
            return False

    def _save_cache(self):
        """保存 BM25 索引到磁盘缓存"""
        import pickle
        try:
            os.makedirs(BM25_CACHE_DIR, exist_ok=True)
            cache_data = {
                "doc_count": len(self.documents),
                "first_doc_hash": hashlib.sha256(self.documents[0].page_content.encode("utf-8")).hexdigest() if self.documents else "",
                "tokenized_docs": self.tokenized_docs,
            }
            with open(BM25_CACHE_FILE, "wb") as f:
                pickle.dump(cache_data, f)
            logger.info(f"  💾 BM25 索引缓存已保存到 {BM25_CACHE_FILE}")
        except Exception as e:
            logger.warning(f"  ⚠️  保存 BM25 缓存失败: {e}")

    def search(self, query: str, top_k: int = None) -> list[tuple[Document, float]]:
        """
        BM25 检索
        
        Args:
            query: 用户查询
            top_k: 返回的文档数
            
        Returns:
            [(Document, score), ...] 按分数降序排列
        """
        if top_k is None:
            top_k = RETRIEVER_COARSE_K

        # 对查询分词
        tokenized_query = list(jieba.cut(query))

        # 计算所有文档的 BM25 分数
        scores = self.bm25.get_scores(tokenized_query)

        # 取 Top K
        scored_docs = sorted(
            zip(self.documents, scores),
            key=lambda x: x[1],
            reverse=True,
        )

        return scored_docs[:top_k]


def hybrid_search(
    vector_docs: list[Document],
    bm25_retriever: BM25Retriever,
    query: str,
    top_k: int = None,
    category: str = None,
) -> list[Document]:
    """
    混合检索：将向量检索结果和 BM25 检索结果加权合并

    使用 Reciprocal Rank Fusion (RRF) + 权重调整策略：
    - 向量检索结果按排名赋分
    - BM25 检索结果按排名赋分
    - 两者加权合并，去重后按总分排序

    Args:
        vector_docs: 向量检索返回的文档（已排序）
        bm25_retriever: BM25 检索器
        query: 用户查询
        top_k: 返回结果数
        
    Returns:
        合并后的 Top K 文档列表
    """
    if top_k is None:
        top_k = RETRIEVER_COARSE_K

    # BM25 检索
    bm25_results = bm25_retriever.search(query, top_k=top_k)

    # 如果指定了分类，过滤 BM25 结果
    if category:
        bm25_results = [
            (doc, score) for doc, score in bm25_results
            if doc.metadata.get("category") == category
        ]

    # 用 RRF（Reciprocal Rank Fusion）计算分数
    # RRF(d) = 1 / (k + rank)，k=60 是业界常用值
    K = 60
    doc_scores: dict[str, dict] = {}  # key: page_content hash

    # 向量检索结果赋分
    for rank, doc in enumerate(vector_docs):
        doc_key = hash(doc.page_content)
        rrf_score = 1.0 / (K + rank + 1)
        weighted_score = rrf_score * HYBRID_VECTOR_WEIGHT
        doc_scores[doc_key] = {
            "doc": doc,
            "score": weighted_score,
            "from": ["vector"],
        }

    # BM25 检索结果赋分
    for rank, (doc, bm25_score) in enumerate(bm25_results):
        doc_key = hash(doc.page_content)
        rrf_score = 1.0 / (K + rank + 1)
        weighted_score = rrf_score * HYBRID_BM25_WEIGHT

        if doc_key in doc_scores:
            # 两种检索都找到了，分数相加（说明这个文档很相关）
            doc_scores[doc_key]["score"] += weighted_score
            doc_scores[doc_key]["from"].append("bm25")
        else:
            doc_scores[doc_key] = {
                "doc": doc,
                "score": weighted_score,
                "from": ["bm25"],
            }

    # 按融合分数降序排列
    sorted_results = sorted(
        doc_scores.values(),
        key=lambda x: x["score"],
        reverse=True,
    )

    # 统计来源分布
    both_count = sum(1 for r in sorted_results[:top_k] if len(r["from"]) > 1)
    vector_only = sum(1 for r in sorted_results[:top_k] if r["from"] == ["vector"])
    bm25_only = sum(1 for r in sorted_results[:top_k] if r["from"] == ["bm25"])

    logger.info(f"  🔀 混合检索融合: 共 {len(doc_scores)} 篇（向量独有 {vector_only} | BM25 独有 {bm25_only} | 双重命中 {both_count}）")

    # 返回文档列表
    return [r["doc"] for r in sorted_results[:top_k]]


def invalidate_bm25_cache():
    """清除 BM25 索引缓存（在知识库更新后调用）"""
    if os.path.exists(BM25_CACHE_FILE):
        try:
            os.remove(BM25_CACHE_FILE)
            logger.info("  🗑️  BM25 索引缓存已清除")
        except Exception as e:
            logger.warning(f"  ⚠️  清除 BM25 缓存失败: {e}")
