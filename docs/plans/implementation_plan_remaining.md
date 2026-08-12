# 面试知识问答 Agent — 待完成计划（Phase 6.2 ~ Phase 9.2）

## 当前已完成总览

| 阶段 | 功能 | 状态 |
|------|------|------|
| Phase 2.1 | Reranker 重排序（SiliconFlow API `bge-reranker-v2-m3`） | ✅ 已完成 |
| Phase 2.2 | 查询改写（DeepSeek LLM + 对话历史感知） | ✅ 已完成 |
| Phase 2.3 | 混合检索（向量 0.6 + BM25 0.4 权重融合） | ✅ 已完成 |
| Phase 3.1 | 多轮对话（ChatHistory + session_id 隔离） | ✅ 已完成 |
| Phase 3.2 | 流式输出（LCEL `.stream()` + SSE 推送） | ✅ 已完成 |
| Phase 3.3 | 分类过滤（Qdrant metadata.category + FieldCondition） | ✅ 已完成 |
| Phase 4.1 | FastAPI REST API（10+ 接口，含 CORS / 静态文件挂载） | ✅ 已完成 |
| Phase 4.2 | 知识库增量更新（MD5 hash 增量检测 + ingest_log.json） | ✅ 已完成 |
| Phase 5.1 | API 认证与限流（X-API-Key / Bearer + 固定窗口限流） | ✅ 已完成 |
| Phase 5.2 | 会话持久化（SessionStore → data/sessions.json） | ✅ 已完成 |
| Phase 5.3 | 健康检查（Qdrant 状态 / 文档向量数 / feature flags） | ✅ 已完成 |
| Phase 6.1 | Web UI（侧边栏多会话 + 问答 + 模拟面试 + 设置抽屉） | ✅ 已完成 |
| Phase 7.1 | 多格式文档支持（PDF, DOCX, PPTX, HTML, MD, TXT） | ✅ 已完成 |
| Phase 7.2 | 文档去重与增量更新清理（MD5 + Content Hash + Qdrant 物理擦除） | ✅ 已完成 |
| Phase 7.3 | 本地文件上传与生命周期管理（Web UI 上传/删除/分类同步） | ✅ 已完成 |
| Phase 7.4 | 自动化数据同步与时效性保证（GitHub Webhook / 定时同步机制） | ⏳ 待开发 |
| Phase 8.1 | 引用来源精细化（source + snippet + category） | ✅ 已完成 |
| Phase 8.2 | 可信度评分（reranker_score 加权 + 三级标签 + 风险提示） | ✅ 已完成 |
| Phase 9.1 | 模拟面试（AI 出题 + 用户答题 + 评分点评 + 总结报告） | ✅ 已完成 |

---

## Phase 6.2 — 交互体验增强

> **目标**：在现有 Web UI 上补全交互细节，提升用户使用的流畅度和可控性。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1~2 天 |
| 效果 | ⭐⭐⭐⭐ |
| 依赖 | 现有前端 + API 支持 |

### 6.2.1 "仅返回来源" 检索模式

> 用户只想快速看哪些文档提到了某关键词，不需要 LLM 生成完整回答。

#### 涉及文件
- **[MODIFY]** `src/schemas.py` — `AskRequest` 新增 `sources_only: bool = False` 字段
- **[MODIFY]** `src/api.py` — `/api/ask` 和 `/api/ask/stream` 判断 `sources_only`，若为 True 只返回检索结果不调用 LLM
- **[MODIFY]** `src/chain.py` — 新增 `retrieve_only()` 函数，执行检索+rerank 但跳过 LLM 生成
- **[MODIFY]** `src/static/index.html` — 输入工具栏增加"仅检索来源"开关按钮
- **[MODIFY]** `src/static/app.js` — 发送请求时携带 `sources_only` 参数，展示结果时切换为来源卡片列表视图

#### 核心逻辑
```python
# chain.py
def retrieve_only(components, question, category=None):
    """仅检索，不生成答案"""
    # 1. 查询改写
    rewritten = _rewrite_query(llm, question, chat_history)
    # 2. 混合检索 + Reranker
    docs = ...
    # 3. 直接返回文档列表（不调用 LLM）
    return {"sources": [...], "rewritten_query": rewritten}
```

---

### 6.2.2 对话导出功能

> 用户面试复习结束后，可以一键导出整段对话为 Markdown 文件。

#### 涉及文件
- **[MODIFY]** `src/api.py` — 新增 `GET /api/sessions/{session_id}/export` 接口，返回 Markdown 格式的对话文本
- **[MODIFY]** `src/static/index.html` — 会话操作区增加"导出"按钮
- **[MODIFY]** `src/static/app.js` — 点击后调用导出接口，触发浏览器下载 `.md` 文件

#### API 设计
```
GET /api/sessions/{session_id}/export
Response: text/markdown 下载流

# 会话: mysql_interview
## 2026-06-09

**用户**: Redis 为什么快？
**AI**: Redis 的高性能主要来自...
```

---

### 6.2.3 Markdown 渲染与代码高亮增强

> 当前使用 `marked.js` 做基础渲染，缺少代码语法高亮，阅读体验一般。

#### 涉及文件
- **[MODIFY]** `src/static/index.html` — 引入 `highlight.js` CDN（CSS + JS）
- **[MODIFY]** `src/static/app.js` — `parseMarkdown()` 中集成 `hljs.highlightElement` 处理 `<pre><code>` 块
- **[MODIFY]** `src/static/style.css` — 代码块样式适配暗色/亮色主题

---

### 6.2.4 暗色/亮色主题切换

> 支持 Dark / Light 主题切换，适应不同使用场景。

#### 涉及文件
- **[MODIFY]** `src/static/style.css` — 用 CSS 变量定义两套配色方案（`:root` / `[data-theme="dark"]`）
- **[MODIFY]** `src/static/index.html` — 侧边栏底部增加主题切换按钮
- **[MODIFY]** `src/static/app.js` — 切换 `document.documentElement.dataset.theme`，持久化到 `localStorage`

---

## Phase 7.1 — 多格式文档支持

> **目标**：知识库从仅支持 Markdown 扩展到 PDF / DOCX / PPTX / HTML，大幅拓宽知识来源。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 2~3 天 |
| 效果 | ⭐⭐⭐⭐⭐（知识库能力质的飞跃） |
| 依赖 | `pypdf>=4.0`, `python-docx>=1.0`, `python-pptx>=0.6.23`, `pdfplumber>=0.10` |

#### 涉及文件
- **[NEW]** `src/doc_loader.py` — 统一多格式文档加载器
- **[MODIFY]** `src/ingest.py` — `load_documents()` 和 `load_new_documents()` 改用 `doc_loader` 加载多格式
- **[MODIFY]** `config.py` — 新增 `SUPPORTED_EXTENSIONS` 配置项
- **[MODIFY]** `requirements.txt` — 新增 `pypdf`, `python-docx`, `python-pptx`, `pdfplumber`

#### 核心逻辑
```python
# src/doc_loader.py
LOADER_MAP = {
    ".md":   TextLoader,
    ".txt":  TextLoader,
    ".pdf":  PyPDFLoader,        # from langchain_community.document_loaders
    ".docx": Docx2txtLoader,
    ".pptx": UnstructuredPowerPointLoader,
    ".html": BSHTMLLoader,
}

def load_file(filepath: str) -> list[Document]:
    ext = os.path.splitext(filepath)[1].lower()
    loader_cls = LOADER_MAP.get(ext)
    if loader_cls is None:
        raise ValueError(f"不支持的文件格式: {ext}")
    return loader_cls(filepath).load()

def load_directory(data_dir: str) -> list[Document]:
    """递归加载目录下所有支持格式的文件"""
    all_docs = []
    for root, _, files in os.walk(data_dir):
        category = os.path.basename(root) if root != data_dir else "其他"
        for fname in files:
            ext = os.path.splitext(fname)[1].lower()
            if ext not in LOADER_MAP:
                continue
            filepath = os.path.join(root, fname)
            docs = load_file(filepath)
            for doc in docs:
                doc.metadata["category"] = category
                doc.metadata["source_type"] = ext
                doc.metadata["filepath"] = filepath
            all_docs.extend(docs)
    return all_docs
```

#### Metadata 扩展
每个文档片段的 metadata 增加：
- `source_type`: 文件格式（`.md` / `.pdf` / `.docx` / `.pptx`）
- `filepath`: 原始文件完整路径
- `title`: 从文件名或文档标题提取

---

## Phase 7.2 — 文档去重与版本管理

> **目标**：避免重复文档片段污染检索结果，支持文档更新替换。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1~2 天 |
| 效果 | ⭐⭐⭐⭐（知识库大了以后必须有） |
| 依赖 | 无额外依赖 |

#### 涉及文件
- **[NEW]** `src/dedup.py` — 文档片段去重模块
- **[MODIFY]** `src/ingest.py` — 在分块后、入库前调用去重
- **[MODIFY]** `src/vectorstore.py` — 新增 `delete_by_source()` 支持按文件名删除旧向量
- **[MODIFY]** `src/api.py` — 新增 `DELETE /api/documents/{source}` 接口，支持从 API 删除指定文档

#### 核心逻辑
```python
# src/dedup.py
import hashlib

def compute_chunk_hash(text: str) -> str:
    """计算文本片段的指纹"""
    normalized = text.strip().lower()
    return hashlib.sha256(normalized.encode()).hexdigest()[:16]

def deduplicate_chunks(chunks: list) -> list:
    """基于内容 hash 去除重复片段"""
    seen = set()
    unique = []
    for chunk in chunks:
        h = compute_chunk_hash(chunk.page_content)
        if h not in seen:
            seen.add(h)
            unique.append(chunk)
    return unique
```

#### 文档更新流程
```
用户上传新版 redis.md
  → 从 Qdrant 删除 source="redis.md" 的所有旧向量
  → 重新分块 + 去重 + 入库
  → 更新 ingest_log.json
```

#### API 新增
```
DELETE /api/documents/{source}   — 删除指定文档的所有向量（用于替换更新）
GET    /api/documents            — 列出已入库文档及其元信息（文件名、分类、片段数、入库时间）
```

---

## Phase 7.3 — 本地文件上传入库

> **目标**：通过 Web UI 直接上传文档文件，无需手动复制到 `data/raw/` 目录。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1 天 |
| 效果 | ⭐⭐⭐⭐（使用体验大幅提升） |
| 依赖 | Phase 7.1 完成 |

#### 涉及文件
- **[MODIFY]** `src/api.py` — 新增 `POST /api/upload` 文件上传接口
- **[MODIFY]** `src/schemas.py` — 新增 `UploadResponse` 模型
- **[MODIFY]** `src/static/index.html` — 设置抽屉增加文件上传区域（拖拽 + 点击选择）
- **[MODIFY]** `src/static/app.js` — 实现文件上传逻辑 + 进度展示
- **[MODIFY]** `src/static/style.css` — 上传区域拖拽样式

#### API 设计
```
POST /api/upload
Content-Type: multipart/form-data
Body: file=<上传文件>, category=<可选分类>

Response:
{
  "status": "success",
  "filename": "redis_deep_dive.pdf",
  "category": "数据库",
  "chunks_count": 42
}
```

#### 流程
```
用户拖拽文件到上传区
  → 前端上传到 /api/upload（支持多文件）
  → 后端保存到 data/raw/{category}/ 目录
  → 调用 doc_loader 加载 + 分块 + 去重 + 入库
  → 更新 ingest_log.json
  → 返回入库结果
```

---

## Phase 7.4 — 自动化数据同步与时效性保证

> **目标**：建立知识库的自动刷新机制，确保离线 RAG 知识库与 GitHub/上游数据源的数据时效性。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1 天 |
| 效果 | ⭐⭐⭐⭐⭐（在实际部署中极其重要） |
| 依赖 | Phase 7.2 和 7.3 已有的更新/删除机制 |

#### 涉及文件
- **[MODIFY]** `src/api.py` — 新增 `POST /api/webhook/github` 接口，接收 GitHub Push 触发事件并进行安全验证。
- **[NEW]** `src/sync_scheduler.py` — 新增后台轻量级同步调度模块（基于异步循环），支持在应用启动时按配置（例如每隔 6 小时）异步运行爬虫和增量入库。
- **[MODIFY]** `config.py` — 新增 Webhook Secret 验证 Token 和定时同步间隔等配置参数。

#### 流程与机制
1. **GitHub Webhook 触发同步**：
   * 上游 GitHub 发生 Commit 推送时，向 `/api/webhook/github` 发送通知。
   * API 验证请求签名（通过 HMAC-SHA256 和配置的 Webhook Secret），防范未授权访问。
   * 验证通过后，在后台线程中异步执行 `src/crawler.py` 的拉取以及 `src/ingest.py` 的增量 Hash 刷新入库。
2. **定时轮询（Cron Task / Scheduler）同步**：
   * 在 `sync_scheduler.py` 中利用轻量级后台线程对 `GITHUB_SOURCES` 进行定时增量扫描与向量库追加/更新同步，无需外界主动通知。

---

## Phase 9.2 — AI 知识点归纳与学习建议

> **目标**：每次问答后自动生成"核心考点摘要"和"关联知识点图谱"，辅助复习。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 1~2 天 |
| 效果 | ⭐⭐⭐⭐（面试复习利器） |
| 依赖 | 现有 DeepSeek LLM + prompt 设计 |

#### 涉及文件
- **[MODIFY]** `src/chain.py` — 新增 `generate_knowledge_summary()` 函数
- **[MODIFY]** `src/schemas.py` — 新增 `KnowledgeSummaryResponse` 模型
- **[MODIFY]** `src/api.py` — 新增 `POST /api/knowledge/summary` 接口
- **[MODIFY]** `src/static/index.html` — AI 回答气泡下方增加"查看考点归纳"展开区
- **[MODIFY]** `src/static/app.js` — 点击后异步调用归纳接口，展示结果
- **[MODIFY]** `src/static/style.css` — 知识点归纳卡片样式

#### Prompt 设计
```python
KNOWLEDGE_SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试辅导专家。请根据以下【问题】和【参考资料】，生成核心考点归纳。

请严格按照以下 JSON 格式返回：
```json
{
  "core_points": ["核心考点1", "核心考点2", "核心考点3"],
  "related_topics": ["关联知识点1", "关联知识点2"],
  "difficulty_analysis": "该知识点的面试难度和出现频率分析（1句话）",
  "study_suggestion": "针对性学习建议（1-2句话）"
}
```"""),
    ("human", "【问题】{question}\n\n【参考资料】\n{context}"),
])
```

#### 前端展示效果
```
┌──────────────────────────────────────┐
│ 📌 核心考点                          │
│ • Redis 单线程 IO 多路复用模型        │
│ • 纯内存操作 vs 磁盘 IO              │
│ • 高效数据结构（跳表、压缩列表等）     │
│                                      │
│ 🔗 关联知识点                         │
│ [epoll模型] [Reactor模式] [内存分配器] │
│                                      │
│ 📊 面试分析                           │
│ 高频考点（90%+出现率），中等难度       │
│                                      │
│ 💡 学习建议                           │
│ 建议深入理解 IO 多路复用原理，对比     │
│ select/poll/epoll 的区别              │
└──────────────────────────────────────┘
```

---

## Phase 10 — 用户学习进度追踪（拓展项）

> **目标**：记录用户的问答和面试历史，生成个人知识薄弱点报告。

| 项目 | 说明 |
|------|------|
| 工作量 | 约 2~3 天 |
| 效果 | ⭐⭐⭐⭐⭐（差异化核心功能） |
| 依赖 | Phase 9.1 + 9.2 完成 |

#### 涉及文件
- **[NEW]** `src/progress_tracker.py` — 学习进度追踪模块
- **[MODIFY]** `src/api.py` — 新增进度相关接口
- **[MODIFY]** `src/schemas.py` — 新增进度报告模型
- **[MODIFY]** `src/static/index.html` — 侧边栏新增"学习报告"入口
- **[NEW]** `src/static/report.html` — 学习报告独立页面（或嵌入主页面）
- **[MODIFY]** `src/static/app.js` — 报告页面交互逻辑

#### 追踪数据
```json
{
  "user_id": "default",
  "history": [
    {
      "timestamp": "2026-06-09T15:30:00",
      "type": "qa",
      "category": "数据库",
      "question": "Redis 为什么快？",
      "confidence": 0.85
    },
    {
      "type": "interview",
      "category": "数据库",
      "score": 72,
      "weak_points": ["IO多路复用", "内存淘汰策略"]
    }
  ]
}
```

#### API 新增
```
GET  /api/progress/{user_id}          — 获取学习进度报告
GET  /api/progress/{user_id}/weak     — 获取薄弱知识点列表
POST /api/progress/{user_id}/reset    — 重置进度数据
```

#### 报告内容
- 各分类的提问次数与覆盖度（雷达图/柱状图数据）
- 模拟面试平均得分趋势
- 薄弱知识点 Top 5 + 针对性推荐题目
- 知识点掌握热力图

---

## 推荐执行顺序

```
优先级 1（核心能力扩展）:
  7.1  多格式文档支持            ← 知识库能力质的飞跃，最高优先
  7.2  文档去重与版本管理        ← 配合 7.1 一起做

优先级 2（交互体验）:
  6.2.3 代码高亮增强             ← 30 分钟搞定，体验提升明显
  6.2.4 暗色主题切换             ← 1~2 小时，用户感知强
  6.2.1 仅检索来源模式           ← 2~3 小时，提供轻量使用方式
  6.2.2 对话导出                 ← 1~2 小时，复习刚需

优先级 3（AI 增强）:
  9.2  知识点归纳                ← 面试复习差异化功能
  7.3  本地文件上传              ← 使用体验从"开发者工具"升级为"产品"

优先级 4（高级功能）:
  10   学习进度追踪              ← 工作量最大，但差异化价值也最高
```

---

## 技术债与改进项

在开发新功能过程中，可以顺手改进的小项：

| 改进项 | 说明 | 建议时机 |
|--------|------|----------|
| 前端构建化 | 当前为纯原生 HTML/JS/CSS，可考虑引入 Vite + Vue3 或 React | Phase 10 前 |
| 日志系统 | 当前用 `print()` 输出，可引入 `loguru` 或 Python `logging` | Phase 7.x 开发时 |
| 单元测试补全 | `tests/` 下仅有基础测试，新模块需补充 | 每个 Phase 同步 |
| Docker 部署 | 完善 `docker-compose.yml`，支持一键部署完整服务 | 所有 Phase 完成后 |
| API 文档 | FastAPI 自带 Swagger UI（`/docs`），确保所有接口有完整描述 | 持续维护 |

---

## 备注

- 当前知识库数据量较小（3 个分类、若干 Markdown 文件），Phase 7.x 完成后数据量会显著增长，届时可能需要调整 `CHUNK_SIZE` 和检索参数
- 所有新接口保持与现有认证（API Key）和限流机制一致
- 前端改动尽量保持现有架构（原生 JS），除非决定做 Phase 10 的报告页面再考虑引入框架
