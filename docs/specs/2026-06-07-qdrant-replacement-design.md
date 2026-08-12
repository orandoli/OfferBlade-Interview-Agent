# Qdrant 向量库替换设计

## 目标

将项目当前使用的 Chroma 向量库直接替换为 Qdrant，并把 Qdrant 作为唯一向量数据库。
从用户视角看，现有 RAG 行为保持一致：爬取 Markdown 文档、构建向量索引、按语义相似度检索、
支持分类过滤、结合 BM25 混合检索、经过 Reranker 精排，最后由 DeepSeek 生成面试问答结果。

## 当前情况

项目目前主要在三个位置使用 Chroma：

- `config.py` 定义 `CHROMA_PERSIST_DIR` 和 `CHROMA_COLLECTION_NAME`。
- `src/ingest.py` 将文档分块写入 Chroma，并加载已有 Chroma 向量库。
- `src/chain.py` 加载 Chroma 做语义检索，并读取全部文档来构建 BM25 关键词索引。

当前本地 Chroma 数据库里有一个名为 `interview_knowledge` 的集合，但集合内向量数量为 0。
项目目前也没有 `data/raw` 原始 Markdown 目录。因此迁移到 Qdrant 后，仍然需要重新执行爬取和
全量构建，才能得到可用于问答的本地知识库。

## 选定方案

使用 LangChain 的 Qdrant 集成，而不是直接使用 `qdrant-client` 原生 API。

这样可以保持项目现有的 LangChain 写法：

- 使用 `QdrantVectorStore.from_documents(...)` 写入文档向量。
- 使用 `QdrantVectorStore.from_existing_collection(...)` 加载已有集合。
- 使用 `as_retriever(...)` 创建语义检索器。
- 继续用 LangChain `Document` 作为检索、BM25、Reranker 和提示词拼接之间的统一数据结构。

本地 Qdrant 默认通过 Docker 运行，地址为 `http://localhost:6333`。
Qdrant 数据通过 Docker volume 映射持久化到项目目录下的 `data/qdrant_storage`。

## 配置设计

将 Chroma 相关配置替换为 Qdrant 相关配置：

- `QDRANT_URL`：默认 `http://localhost:6333`。
- `QDRANT_API_KEY`：默认空字符串，本地 Docker 不需要。
- `QDRANT_COLLECTION_NAME`：默认 `interview_knowledge`。
- `QDRANT_TIMEOUT`：用于本地入库和检索的请求超时时间。

应用代码不再使用：

- `CHROMA_PERSIST_DIR`
- `CHROMA_COLLECTION_NAME`

集合名继续沿用 `interview_knowledge`，避免项目术语发生不必要变化。

## 依赖设计

新增依赖：

- `qdrant-client`
- `langchain-qdrant`

保留现有的检索、重排、API 和爬虫相关依赖。

## 本地服务设计

新增 `docker-compose.yml`，提供本地 Qdrant 服务：

- 使用官方 Qdrant 镜像。
- HTTP 端口映射为 `6333`。
- gRPC 端口映射为 `6334`。
- 持久化目录映射为 `./data/qdrant_storage:/qdrant/storage`。

预期启动命令：

```powershell
docker compose up -d qdrant
```

## 入库流程

`src/ingest.py` 保持现有公开入口不变：

- `get_embeddings()`
- `load_documents()`
- `split_documents()`
- `build_vectorstore()`
- `load_vectorstore()`
- `run_ingest(rebuild=False)`

内部实现改为：

1. `build_vectorstore()` 将分块后的文档写入 Qdrant。
2. `load_vectorstore()` 返回 Qdrant vector store 实例。
3. `run_ingest(rebuild=True)` 在重建前删除已有 Qdrant collection。
4. 增量模式继续复用 `data/ingest_log.json`。
5. 如果 Qdrant 不可用，入库流程应给出清晰错误，提示用户先启动 Qdrant 服务。

当前增量逻辑会追加新增或修改过的文档，但不会删除修改前遗留的旧向量。
这个限制在当前 Chroma 版本中已经存在，本次迁移不额外处理，后续可单独优化。

## 检索流程

`src/chain.py` 将加载 Qdrant，而不是 Chroma。

问答流程保持不变：

1. 如果开启查询改写，先改写用户问题。
2. 从 Qdrant 检索 `RETRIEVER_COARSE_K` 个语义候选片段。
3. 如果指定分类，则使用 Qdrant metadata filter 做分类过滤。
4. 如果开启混合检索，则将语义检索结果与 BM25 结果融合。
5. 使用 Reranker 对候选片段精排。
6. 调用 DeepSeek 流式生成答案。
7. 将来源、查询改写和对话轮数写入 `components["_last_result"]`。

## 分类列表与 BM25

当前 Chroma 实现依赖私有 collection API 获取全部 metadata 和文档内容。
迁移到 Qdrant 后，需要替换为 Qdrant scroll 查询。

新增一个轻量辅助模块 `src/vectorstore.py`，集中管理 Qdrant 相关操作：

- 创建或加载 Qdrant vector store。
- 删除 collection，用于全量重建。
- 滚动读取全部已入库文档及 payload。
- 获取可用分类列表。

`chain.py` 和 `ingest.py` 通过这个辅助模块调用 Qdrant，避免在多个文件里散落 Qdrant 细节。

BM25 索引从 Qdrant scroll 返回的文档构建。每个点的 payload 应包含：

- `page_content`
- `metadata`，其中包括 `source` 和 `category`

## API 行为

FastAPI 路由保持不变：

- `POST /api/ask`
- `POST /api/ask/stream`
- `POST /api/ingest`
- `POST /api/crawl`
- `GET /api/categories`
- 会话管理接口
- `GET /api/health`

API 启动时依赖 Qdrant 可连接。如果 Qdrant 未启动，启动日志应给出清晰警告；
问答接口继续按现有方式返回 503，提示 RAG 系统未就绪。

## 错误处理

需要明确处理的用户可见错误：

- Qdrant 服务未启动。
- Qdrant collection 尚不存在。
- 缺少 Embedding API Key。
- 缺少 DeepSeek API Key。
- `data/raw` 不存在或为空。

错误风格沿用当前项目：CLI/API 日志中给出简短、可执行的中文提示。

## 测试与验证

最低验证项：

1. 运行 `python -m compileall main.py config.py src`。
2. 检查 `qdrant_client` 和 `langchain_qdrant` 能否正常导入。
3. 如果本地 Docker/Qdrant 已启动，检查 Qdrant 连接状态。
4. 运行 `python main.py --help`。
5. 如果已有 `data/raw` 文档，运行 `python main.py --rebuild`，并确认 Qdrant collection 向量数量大于 0。

如果本机没有启动 Docker 或 Qdrant，则运行期入库和检索验证可以跳过，但需要明确说明；
语法检查和导入检查仍应完成。

## 不在本次范围

本次迁移不做以下事情：

- 不保留 Chroma 作为 fallback。
- 不迁移已有 Chroma 向量，因为当前 Chroma 集合为空。
- 不重构 FastAPI 流式接口实现。
- 不处理 API 全局会话状态的并发问题。
- 不实现修改或删除 Markdown 后的旧向量清理。

这些可以在 Qdrant 跑通后作为独立优化继续推进。
