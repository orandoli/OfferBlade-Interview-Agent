# OfferBlade — 已完成功能设计与使用指南 (Completed Features Guide)

本项目已完成从 Naive RAG 到 Advanced RAG 的全面演进，并配备了生产级 API 认证限流、多会话持久化、多格式文档上传与去重、智能模拟面试与异步考点归纳等完整功能。

本篇文档对所有 **已完成功能** 的技术实现、架构设计、接口调用及前端交互进行系统性汇总，方便后续开发与维护。

---

## 目录
1. [系统总体架构 (System Architecture)](#1-系统总体架构-system-architecture)
2. [代码目录与文件职责 (Directory Structure & Code Map)](#2-代码目录与文件职责-directory-structure--code-map)
3. [核心 RAG 检索与生成链路 (RAG Pipeline)](#3-核心-rag-检索与生成链路-rag-pipeline)
4. [多格式知识库构建与去重 (Knowledge Base Ingestion & Deduplication)](#4-多格式知识库构建与去重-knowledge-base-ingestion--deduplication)
5. [生产级 API 服务与安全性 (Production API & Security)](#5-生产级-api-服务与安全性-production-api--security)
6. [前端交互与高级视觉体验 (Web UI & UX)](#6-前端交互与高级视觉体验-web-ui--ux)
7. [高级 AI 面试与考点归纳 (Advanced AI Mock Interview & Summary)](#7-高级-ai-面试与考点归纳-advanced-ai-mock-interview--summary)
8. [核心配置指南 (.env Configuration)](#8-核心配置指南-env-configuration)
9. [主要 API 接口清单 (API Reference)](#9-主要-api-接口清单-api-reference)

---

## 1. 系统总体架构 (System Architecture)

系统基于 **Qdrant 向量数据库** 与 **DeepSeek/LangChain** 构建，采用模块化设计，具备混合检索、重排序、文档解析、模拟面试等核心功能。

### 1.1 RAG 检索与生成流式流程
```mermaid
graph TD
    A[用户提问] --> B(查询改写 Query Rewrite)
    B --> C{检索模式判断}
    C -->|仅检索来源| D[跳过生成]
    C -->|混合检索 RAG| E[Qdrant 向量检索]
    C -->|混合检索 RAG| F[BM25 文本检索]
    E --> G[多路召回合并]
    F --> G
    G --> H[BGE-Reranker 重排序]
    H --> I[检索片段卡片渲染]
    I --> J{模式判断}
    J -->|仅检索模式| K[返回片段与可信度得分]
    J -->|普通问答| L[Prompt 组装并调用 LLM]
    L --> M[SSE 流式返回答案 + 元数据]
```

### 1.2 知识库载入与去重流程
```mermaid
graph TD
    A[用户上传文档] --> B{文件格式检测}
    B -->|PDF| C[PyPDFLoader]
    B -->|DOCX| D[Docx2txtLoader]
    B -->|PPTX| E[PPTXLoader]
    B -->|HTML| F[BSHTMLLoader]
    B -->|MD/TXT| G[TextLoader]
    C --> H[文档切片 Document Splitting]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[归一化文本 Content Hash 计算]
    I --> J{去重校验与日志记录}
    J -->|已存在无修改| K[跳过忽略]
    J -->|新建/已修改| L[生成新向量点写入 Qdrant]
    M[删除文档请求] --> N[获取 metadata.source]
    N --> O[从 Qdrant 中物理擦除所有对应 Point]
```

---

## 2. 代码目录与文件职责 (Directory Structure & Code Map)

在项目工程化改造后，各个核心模块职责明确划分如下：

```
OfferBlade/
├── src/
│   ├── api.py                  # FastAPI 主程序：路由定义、权限校验与限流逻辑
│   ├── chain.py                # LangChain 与 LCEL 核心业务：RAG 检索生成、模拟面试、知识点归纳
│   ├── schemas.py              # Pydantic 实体与接口请求/响应 schema 规范
│   ├── config.py               # 环境变量加载与系统运行态默认值定义
│   ├── doc_loader.py           # 多格式文档解析器：适配 PDF, DOCX, PPTX, HTML 等
│   ├── ingest.py               # 知识库增量入库脚本：文本切分、MD5 增量同步
│   ├── dedup.py                # 内容哈希计算与向量库数据清洗工具
│   ├── reranker.py             # SiliconFlow 重排序模型调用模块
│   ├── hybrid_retriever.py     # Qdrant 与 BM25 混合检索器封装
│   ├── session_store.py        # 基于本地文件的多轮对话状态持久化机制
│   ├── crawler.py              # 面试资料爬取脚本
│   └── static/                 # Web 前端静态资源
│       ├── index.html          # Web UI 结构定义
│       ├── app.js              # 前端交互、SSE 接收、主题切换与 Markdown 渲染逻辑
│       └── style.css           # 包含暗色/亮色切换的渐变磨砂玻璃风 UI 样式
├── docs/
│   ├── plans/                  # 阶段方案与实施计划
│   └── specs/                  # 已完成功能设计与使用指南 (本文件)
├── data/                       # 存放持久化会话、知识源文件及本地日志
├── tests/                      # 单元测试与端到端集成测试集
├── README.md                   # 基础启动与通用命令行指南
└── requirements.txt            # 项目依赖依赖清单
```

---

## 3. 核心 RAG 检索与生成链路 (RAG Pipeline)

### 3.1 查询改写 (Query Rewrite)
- **原理**: 解决用户追问时指代不清的问题（例如：用户先问“Redis 为什么快？”，再追问“什么是多路复用？”）。系统会结合最近数轮的 `ChatHistory`，调用大模型将当前问题改写为具有独立检索含义的完整学术问题。
- **启用配置**: `.env` 中 `QUERY_REWRITE_ENABLED=true`。
- **对应逻辑**: [chain.py](file:///c:/Users/orando/Desktop/OfferBlade/src/chain.py) 中的 `_rewrite_query()`。

### 3.2 混合检索 (Hybrid Search)
- **技术实现**: 
  - **稠密检索**: 通过 `Qdrant` 进行向量相似度匹配，召回语义相关内容。
  - **稀疏检索**: 采用 `rank_bm25` 对所有清洗切分后的文档块进行关键词匹配，保证专有名词与技术命令的高召回。
  - **权重融合**: 对向量数据库返回的得分与 BM25 计算出的得分进行线性加权融合（混合比例默认为 `Vector: 0.6`，`BM25: 0.4`）。

### 3.3 精排机制 (Reranking)
- **技术实现**: 混合检索出 20 个候选分块后，调用 SiliconFlow 的 `bge-reranker-v2-m3` 精排模型重新计算相关度，提取前 `RETRIEVER_TOP_K=5` 个最高相关性片段注入 Prompt。
- **对应文件**: [reranker.py](file:///c:/Users/orando/Desktop/OfferBlade/src/reranker.py)。

### 3.4 类别过滤 (Category Filter)
- **技术实现**: 检索请求支持带上 `category` 参数（对应学科分类，如 `MySQL`, `Redis`, `计算机网络` 等）。系统在检索 Qdrant 时自动构建 `FieldCondition(key="metadata.category", match=MatchValue(value=category))`，防止多类别知识交叉污染。

### 3.5 可信度校准与来源展示
- **可信度校准**: 提取精排返回的分数：
  - **高可信度 (>= 0.70)**: 标记为 `高可信度`。
  - **中可信度 (0.35 ~ 0.69)**: 标记为 `中可信度`。
  - **低可信度 (< 0.35)**: 标记为 `参考级别`，并附带黄色高危风险提示（警惕 AI 幻觉）。
- **来源展示**: 每一个 AI 回答都会提取匹配文档块的元数据，显示其 `文件名 (source)`、`对应行/片段`、`可信度分值` 和 `相关性标签`，并支持悬浮展开。

---

## 4. 多格式知识库构建与去重 (Knowledge Base Ingestion & Deduplication)

### 4.1 多格式解析能力
系统独立开发的 [doc_loader.py](file:///c:/Users/orando/Desktop/OfferBlade/src/doc_loader.py) 适配了多种常用加载器，能够提取干净内容：
- **Markdown / TXT**: 强制以 `utf-8` 编码载入，避免 Windows 默认编码错误。
- **PDF**: 基于 `PyPDFLoader` 进行高精度版面文本提取。
- **Word (.docx)**: 使用 `Docx2txtLoader` 抽取。
- **PPTX**: 独立编写的 PowerPoint 解析逻辑，在获取表格和图形内容时进行了文本串联，避免重量级库的死锁。
- **HTML**: 使用 `BSHTMLLoader` 清理所有样式和脚本，仅保留真实文本体。

### 4.2 向量库双重去重与生命周期
- **MD5 文件哈希**: `ingest.py` 运行时，会计算物理文件的 MD5 哈希，并记录在 `data/ingest_log.json` 中。未修改的文件直接跳过，提高处理速度。
- **Content Hash 片段去重**: 为了防止相同文档内容切分后产生重复的向量点，系统对切片文本进行了归一化，通过 `SHA-256` 计算内容哈希，若向量库已存在相同哈希的 Point，则自动跳过，有效降低向量库体积。
- **物理擦除 (Physical Delete)**: 用户在前端删除某一文档或上传新版本文档时，系统会基于 `metadata.source` 的唯一标识，对 Qdrant 数据库发起 `delete_points` 命令，物理清空该文档的所有分块，彻底避免脏数据堆积。

---

## 5. 生产级 API 服务与安全性 (Production API & Security)

### 5.1 API 认证 (Authentication)
- **实现方式**: 接口层配有全局 API 拦截器。支持请求头中携带 `X-API-Key: <key>` 或标准的 `Authorization: Bearer <key>` 标头。
- **对应参数**: `.env` 中 `API_KEY_REQUIRED=true` 并且 `API_KEYS=key1,key2`（支持多 key 配置）。

### 5.2 访问限流 (Rate Limiting)
- **算法机制**: 基于内存的“固定时间窗口 (Fixed Window)”算法。
- **控制粒度**: 可细化对各个 API Key 的调用频率限制，在发生流量骤增时拦截并返回 `HTTP 429 Too Many Requests`。
- **配置项**: `RATE_LIMIT_REQUESTS=30`（最大次数），`RATE_LIMIT_WINDOW=60`（窗口秒数）。

### 5.3 会话持久化 (Session Persistence)
- **机制**: 由 `SessionStore` 管理所有多轮对话。多轮会话记录将自动以 JSON 格式序列化到本地的 `data/sessions.json`。
- **历史限制**: 支持设置最大会话历史轮数 `SESSION_MAX_ROUNDS=10`，保障长会话中 LLM Token 的开销保持在可控范围内。

### 5.4 健康检查 API
- **路径**: `GET /api/health`
- **监控维度**: Qdrant 数据库连通性、向量库总 Point 数量、安全认证开关状态、限流配置以及各项 RAG 算法模块的开关标志。

---

## 6. 前端交互与高级视觉体验 (Web UI & UX)

前端采用现代精美深色系搭配炫彩渐变与磨砂玻璃风格，旨在提供卓越的视觉效果。

### 6.1 代码高亮 (Syntax Highlighting)
- **原理**: 针对老旧 markdown 解析器的 `[object Object]` 错误和反引号暴露问题，改用兼容最新 `marked.js` 的流式渲染器配置（`marked.use({ renderer })`），在运行时提取语言类型并使用 `highlight.js` 进行彩色着色渲染。

### 6.2 双色主题切换 (Light/Dark Mode)
- **机制**: 全局配色抽取在 CSS 变量（`:root` / `[data-theme="light"]`）中。支持一键在亮色和暗色主题间切换。系统会自动记录并在 LocalStorage 中持久化用户的色彩选择，页面刷新不闪烁。

### 6.3 仅检索文档模式 (Sources Only Mode)
- **功能**: 前端输入区配有“仅检索文档”的快速开关。开启后，系统只通过混合检索和重排序模块抓取知识库内的候选段落，跳过 LLM 的生成过程，以便用户快速核对知识源头。

### 6.4 会话一键导出 (Markdown Export)
- **功能**: 在聊天窗口顶栏设置一键“导出”按钮。调用 `/api/sessions/{session_id}/export` 生成标准格式的 Markdown 文件流。导出的文件层级清晰，适合作为复习笔记保存。

---

## 7. 高级 AI 面试与考点归纳 (Advanced AI Mock Interview & Summary)

### 7.1 智能模拟面试 (Mock Interview)
- **出题模块**: 用户可自由选择技术类别（如 Java, MySQL）和考题难度（初级、中级、高级）。系统根据定制的 `GENERATE_QUESTIONS_PROMPT` 从知识库中检索对应背景资料，自动生成 3~10 道针对性强的实战考题。
- **点评模块**: 收集用户答案后，系统从“准确性 (40%)”、“完整性 (30%)”、“表达 (15%)”与“深度 (15%)”四个核心维度展开百分制打分与等级评定，并给出亮点分析和具体的改进建议。

### 7.2 异步 AI 考点归纳 (Knowledge Summary)
- 在面试回答生成完毕后，对话卡片下方会出现一个“查看考点归纳”按钮。
- **异步处理**: 点击后，前端会异步请求 `/api/knowledge/summary`。后端在不干扰前端正常流式会话的前提下，快速检索相关的文档并生成结构化的**核心考点、关联知识点、面试难度分析**与**复习建议**。
- **视觉呈现**: 前端将异步返回的数据格式化为精美卡片呈现，实现深度的薄弱点扫盲。

---

## 8. 核心配置指南 (.env Configuration)

在项目根目录创建 `.env`，可以根据需要动态调整系统的全部核心运行参数：

```env
# ----------------------------------------------------
# 1. 基础大模型与重排序 API 配置
# ----------------------------------------------------
OPENAI_API_KEY=sk-xxxx...               # 用于 DeepSeek/LLM 服务的 API 密钥
OPENAI_API_BASE=https://api.deepseek.com/v1  # LLM API 接入端点
LLM_MODEL=deepseek-chat                  # 默认 LLM 模型名称

SILICONFLOW_API_KEY=sk-xxxx...           # 用于 Reranker (SiliconFlow) 的密钥
RERANKER_API_BASE=https://api.siliconflow.cn/v1 # Reranker API 接入端点
RERANKER_MODEL=BAAI/bge-reranker-v2-m3   # 精排模型

# ----------------------------------------------------
# 2. Qdrant 向量数据库配置
# ----------------------------------------------------
QDRANT_URL=http://localhost:6333         # Qdrant 服务端点
QDRANT_API_KEY=                          # Qdrant 安全密钥（可选）
QDRANT_COLLECTION=interview_knowledge   # 向量库的 collection 名称

# ----------------------------------------------------
# 3. RAG 核心参数开关
# ----------------------------------------------------
QUERY_REWRITE_ENABLED=true               # 开启查询改写
HYBRID_RETRIEVAL_WEIGHT_VECTOR=0.6      # 稠密检索加权比
HYBRID_RETRIEVAL_WEIGHT_BM25=0.4        # 稀疏检索加权比
RETRIEVER_TOP_K=5                        # 精排最终返回分块数

# ----------------------------------------------------
# 4. API 认证与访问控制
# ----------------------------------------------------
API_KEY_REQUIRED=true                    # 强制开启 API-Key 安全校验
API_KEYS=key1,key2                       # 许可的 API-Key 列表（逗号分隔）
RATE_LIMIT_ENABLED=true                  # 开启访问频率限流
RATE_LIMIT_REQUESTS=30                   # 限制周期内最大请求量
RATE_LIMIT_WINDOW=60                     # 限流窗口时长（秒）

# ----------------------------------------------------
# 5. 多轮对话持久化
# ----------------------------------------------------
SESSION_STORE_PATH=data/sessions.json    # 会话持久化存储位置
SESSION_MAX_ROUNDS=10                    # 最长上下文历史轮数
```

---

## 9. 主要 API 接口清单 (API Reference)

系统通过 FastAPI 提供了完整的 API 服务，支持外部系统集成：

### 9.1 问答接口 (QA Endpoints)
* **`POST /api/ask`** (非流式问答)
  - *请求体*: `AskRequest` (包含 `question`, `session_id`, `category`, `sources_only` 等)
  - *返回值*: `AskResponse` (包含生成的 `answer`、`sources` 以及 `rewritten_query`)
* **`POST /api/ask/stream`** (流式问答)
  - *协议*: Server-Sent Events (SSE)
  - *推送数据*: 问答文本块 (`event: message`)，尾部附带关联的文献元数据 (`event: metadata`)。

### 9.2 文档管理 (Document Endpoints)
* **`POST /api/ingest`** (上传并加载文档)
  - *类型*: `multipart/form-data`
  - *接收*: `files` (支持多文件上传)，`category` (指定知识分类)
  - *功能*: 解析文件，运行 SHA-256 去重并增量导入 Qdrant。
* **`POST /api/crawl`** (发起爬虫同步)
  - *参数*: `url`
  - *功能*: 异步抓取特定面试网页内容并导入向量库。
* **`DELETE /api/documents`** (物理删除文档)
  - *参数*: `source` (文档唯一物理路径/名称)
  - *功能*: 清除本地缓存记录，并在 Qdrant 数据库中物理擦除相关 Points。

### 9.3 会话与数据导出 (Session Endpoints)
* **`GET /api/sessions`** (获取会话列表)
* **`GET /api/sessions/{session_id}`** (获取单个会话历史)
* **`DELETE /api/sessions/{session_id}`** (清空单个会话)
* **`GET /api/sessions/{session_id}/export`** (会话导出 Markdown)
  - *返回值*: 返回具有 `attachment; filename=session_xxx.md` 特性的文本流，直接在客户端唤起下载。

### 9.4 监控与考点归纳 (Monitoring & Advanced AI)
* **`GET /api/health`** (健康状态检查)
* **`POST /api/knowledge/summary`** (知识考点归纳)
  - *请求体*: `KnowledgeSummaryRequest` (包含 `question` 和 `answer`)
  - *返回值*: 格式化的考点卡片数据（包括 `core_points`、`difficulty`、`suggestions` 等）。
