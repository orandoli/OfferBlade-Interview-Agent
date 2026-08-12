# 面试知识问答 Agent — 优化计划

## 当前状态

MVP 已完成，具备：爬虫抓取 → 文档分块 → Qdrant 向量化 → DeepSeek RAG 问答。
属于 **Naive RAG**，以下是从 Naive → Advanced → Production 的优化路线。

---

## Phase 2 — 检索质量优化（效果提升最大）

### 2.1 Reranker 重排序

> **目标**：检索出 20 条候选 → 用 Cross-Encoder 精排 → 取 Top 5，大幅提升精准度

| 项目 | 说明 |
|------|------|
| 工作量 | 约 2~3 小时 |
| 效果 | ⭐⭐⭐⭐⭐（业界公认收益最高的优化点） |
| 依赖 | `bge-reranker-v2-m3`（API 或本地） |

#### 涉及文件
- **[NEW]** `src/reranker.py` — 重排序模块
- **[MODIFY]** `src/chain.py` — 在检索后加入 reranker 步骤
- **[MODIFY]** `config.py` — 新增 reranker 配置项

#### 核心逻辑
```python
# 1. 先粗检索 20 条
coarse_docs = retriever.invoke(question, k=20)
# 2. Reranker 精排
reranked = reranker.rerank(question, coarse_docs)
# 3. 取 Top 5 喂给 LLM
top_docs = reranked[:5]
```

---

### 2.2 查询改写（Query Rewrite）

> **目标**：用户口语化问题 → LLM 改写为专业问题 → 再检索，提升召回率

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1~2 小时 |
| 效果 | ⭐⭐⭐（对口语化输入效果明显） |
| 依赖 | 无额外依赖，用现有 DeepSeek |

#### 涉及文件
- **[MODIFY]** `src/chain.py` — 在检索前加查询改写步骤

#### 示例
```
用户输入: "redis咋这么快啊"
  ↓ 改写
专业问题: "Redis 高性能的原因是什么？请从数据结构、IO模型、内存管理等角度分析"
  ↓ 检索
召回更精准的知识片段
```

---

### 2.3 混合检索（Hybrid Search）

> **目标**：向量语义检索 + BM25 关键词检索结合，互补短板

| 项目 | 说明 |
|------|------|
| 工作量 | 约 3~4 小时 |
| 效果 | ⭐⭐⭐⭐（防止漏掉精确关键词匹配） |
| 依赖 | `rank_bm25` |

#### 涉及文件
- **[NEW]** `src/hybrid_retriever.py` — 混合检索器
- **[MODIFY]** `src/chain.py` — 替换单一 retriever 为混合检索
- **[MODIFY]** `requirements.txt` — 新增 `rank_bm25`

#### 核心逻辑
```python
from langchain.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever

ensemble = EnsembleRetriever(
    retrievers=[vector_retriever, bm25_retriever],
    weights=[0.6, 0.4]  # 语义检索权重更高
)
```

---

## Phase 3 — 对话体验优化

### 3.1 多轮对话支持

> **目标**：支持上下文追问，如"你刚才说的B+树能详细讲讲吗？"

| 项目 | 说明 |
|------|------|
| 工作量 | 约 半天 |
| 效果 | ⭐⭐⭐⭐（面试模拟必须的功能） |
| 依赖 | `langchain_core` 内置 |

#### 涉及文件
- **[MODIFY]** `src/chain.py` — 加入 ChatMessageHistory + RunnableWithMessageHistory
- **[MODIFY]** `main.py` — 传递 session_id 维护对话上下文

---

### 3.2 流式输出（Streaming）

> **目标**：像 ChatGPT 一样逐字输出，用户体验大幅提升

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1~2 小时 |
| 效果 | ⭐⭐⭐（体验优化，非功能性） |
| 依赖 | 无，LCEL 原生支持 |

#### 核心改动
```python
# 将 chain.invoke() 改为 chain.stream()
for chunk in chain.stream(question):
    print(chunk, end="", flush=True)
```

---

### 3.3 知识库分类过滤

> **目标**：按技术栈（Java/MySQL/Redis/网络）过滤检索范围

| 项目 | 说明 |
|------|------|
| 工作量 | 约 3~4 小时 |
| 效果 | ⭐⭐⭐（大知识库时效果明显） |

#### 涉及文件
- **[MODIFY]** `src/ingest.py` — 文档入库时打 metadata tag
- **[MODIFY]** `src/chain.py` — 检索时支持 filter 参数
- **[MODIFY]** `main.py` — 用户可选择技术领域

---

## Phase 4 — 接口化与生产化

### 4.1 FastAPI REST API

> **目标**：封装为 HTTP 接口，为前端对接做准备

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1 天 |
| 效果 | ⭐⭐⭐⭐⭐（接前端的前提） |

#### 涉及文件
- **[NEW]** `src/api.py` — FastAPI 路由定义
- **[NEW]** `src/schemas.py` — 请求/响应模型

#### 接口设计
```
POST /api/ask           — 提问
POST /api/ingest        — 触发知识库构建
GET  /api/health        — 健康检查
GET  /api/categories    — 获取知识库分类列表
```

---

### 4.2 知识库增量更新

> **目标**：新增文档不用全量重建，只新增的向量化入库

| 项目 | 说明 |
|------|------|
| 工作量 | 约 半天 |
| 效果 | ⭐⭐⭐（知识库大了以后必须有） |

#### 涉及文件
- **[MODIFY]** `src/ingest.py` — 支持增量模式，记录已入库文件的 hash
- **[NEW]** `data/ingest_log.json` — 记录已入库文件列表

---

## 推荐执行顺序

```
Phase 2.1  Reranker 重排序          ← 效果提升最大，优先做
Phase 2.2  查询改写                 ← 简单，顺手加
Phase 3.2  流式输出                 ← 2小时，体验飞升
Phase 3.1  多轮对话                 ← 面试模拟核心功能
Phase 2.3  混合检索                 ← 知识库大了再加
Phase 3.3  分类过滤                 ← 同上
Phase 4.1  FastAPI                  ← 准备接前端时做
Phase 4.2  增量更新                 ← 最后做
```

## Open Questions

> [!IMPORTANT]
> **Q1：是否全部优化点都要做？还是挑几个重点先做？**

> [!NOTE]
> **Q2：Reranker 用本地模型还是 API？**
> - 本地：`bge-reranker-v2-m3`（需下载约 1GB）
> - API：SiliconFlow 也提供 Reranker API（和 Embedding 一样的平台）
