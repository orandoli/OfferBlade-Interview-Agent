# 拟定优化方向与详细实施方案 (Upcoming Optimization & Execution Plans)

此文档梳理了本项目后续的三个核心优化阶段，每个阶段均给出了**技术实现方案**、**涉及代码模块**及**验证标准**。您可以随时指定其中任意一项，我们即可立即按计划投入编码实现。

---

## 目录
1. [Phase 10 — 用户学习进度追踪与可视化大屏](#1-phase-10--用户学习进度追踪与可视化大屏)
2. [Phase 7.4 — 自动化数据同步与 GitHub Webhook](#2-phase-74--自动化数据同步与-github-webhook)
3. [生产级容器化部署与全局日志规范化](#3-生产级容器化部署与全局日志规范化)

---

## 1. Phase 10 — 用户学习进度追踪与可视化大屏

### 1.1 核心功能说明
为了给用户建立清晰的面试准备画像，系统需要记录每一次的问答和模拟面试历史，并自动提炼出薄弱的技术要点，通过雷达图和折线图在大屏上直观反映。

### 1.2 技术实现方案
* **数据模型设计 (`src/schemas.py`)**:
  - 新增 `UserProgress` 模型，记录提问次数、分类占比、模拟面试平均得分、最高得分以及被判定为弱项的知识点 Top 5。
* **数据本地持久化**:
  - 采用类似会话管理的设计，自动将用户的学习痕迹持久化序列化写入 `data/user_progress.json`。
* **后台分析服务 (`src/progress_tracker.py` [NEW])**:
  - 在每次 `/api/ask` 和 `/api/interview/evaluate` 接口返回前，后台异步更新进度统计：
    - 根据每次面试评估结果中 `improvements` 的关键词，提炼出扣分频次最高的 Top 5 盲点。
    - 记录每次面试时间戳与得分，方便形成走势数据。
* **API 接口支持 (`src/api.py`)**:
  - `GET /api/progress`：获取可视化图表所需的结构化数据。
  - `POST /api/progress/reset`：重置当前进度数据。
* **前端大屏与图表渲染 (`src/static/`)**:
  - 在 `index.html` 中挂载 **Chart.js (CDN)** 库。
  - 侧边栏底部增设“学习进度大屏”入口。点击后以磨砂玻璃透效弹窗形式拉起数据看板：
    1. **掌握度雷达图 (Radar Chart)**：对应 MySQL, Redis, Java 等分类的复习深度。
    2. **面试成绩起伏折线图 (Line Chart)**：记录数次面试得分曲线。
    3. **薄弱考点标签云**：高亮展示系统分析出的考点短板。

### 1.3 涉及文件
* **[NEW]** `src/progress_tracker.py` — 数据统计与分析引擎
* **[MODIFY]** `src/api.py` — 新建进度获取/重置接口，并在问答/面试评估时触发打点
* **[MODIFY]** `src/static/index.html` — 添加大屏数据看板的 DOM 结构，引入 Chart.js
* **[MODIFY]** `src/static/app.js` — 接入 API 异步拉取进度数据并实例化图表
* **[MODIFY]** `src/static/style.css` — 适配亮暗主题的毛玻璃数据大屏样式

---

## 2. Phase 7.4 — 自动化数据同步与 GitHub Webhook

### 2.1 核心功能说明
当上游面试题库（如 GitHub 存储库）发生内容更新时，或者在应用启动后，系统能够自动同步拉取最新文档，避免手动运行 crawl 和 ingest 脚本，保证 RAG 检索知识源的实时性。

### 2.2 技术实现方案
* **Webhook 触发器 (`POST /api/webhook/github` [NEW])**:
  - 支持 GitHub Push Event 触发。
  - **安全签名校验**: 获取 HTTP Header 中的 `X-Hub-Signature-256` 头部，利用 `HMAC-SHA256` 和配置的 `GITHUB_WEBHOOK_SECRET` 对 Payload 校验签名，拒绝伪造请求。
  - 验证成功后，通过 FastAPI `BackgroundTasks` 在后台静默运行 `src/crawler.py` 抓取文件并调用 `src/ingest.py` 进行增量向量入库。
* **定时扫描调度器 (`src/sync_scheduler.py` [NEW])**:
  - 采用 Python 异步协程（`asyncio.create_task`）实现简易后台轮询循环。
  - 随 FastAPI 应用启动（在 `lifespan` 阶段）挂载运行。
  - 读取参数 `SYNC_INTERVAL_HOURS`，每隔固定周期（例如 24 小时）在后台静默发起 GitHub 面试题库增量抓取和向量更新。

### 2.3 涉及文件
* **[NEW]** `src/sync_scheduler.py` — 后台轮询与同步协程管理器
* **[MODIFY]** `src/api.py` — 新增 `/api/webhook/github` 接口，并在应用启动时启动调度任务
* **[MODIFY]** `config.py` 与 `.env` — 增加 `GITHUB_WEBHOOK_SECRET`、`AUTO_SYNC_ENABLED`、`SYNC_INTERVAL_HOURS` 环境变量。

---

## 3. 生产级容器化部署与全局日志规范化

### 3.1 核心功能说明
移除项目中所有散乱的 `print` 代码输出，建立统一的结构化滚动日志系统，并通过多阶段 Docker 镜像实现本地一键持久化启动服务。

### 3.2 技术实现方案
* **结构化日志系统 (Logging / Loguru)**:
  - 统一引入 Python 的 logging 模块或 `loguru` 库。
  - 定义统一日志级别（`LOG_LEVEL=INFO`）和滚动日志输出到 `data/logs/app.log`。
  - 全面清理 API 服务、知识库解析器、改写链中的 `print` 输出，替换为带时间戳、级别 (INFO/WARN/ERROR) 和所属类的结构化日志。
* **Docker 一键编排 (Docker Compose)**:
  - 编写多阶段构建的 `Dockerfile`，对依赖包进行轻量化压缩，加速镜像打包与拉取。
  - 编写 `docker-compose.yml` 配置文件：
    - **Qdrant DB 服务容器**：映射端口 6333，Volume 挂载持久化存储路径 `data/qdrant_storage`。
    - **FastAPI Backend 服务容器**：依赖 Qdrant 启动。Volume 挂载 `.env` 配置、`data/sessions.json` 存储以及 `data/raw/` 上传目录。实现应用崩溃自启、状态数据物理隔离不丢失。

### 3.3 涉及文件
* **[NEW]** `Dockerfile` — 多阶段 Python 环境镜像构建文件
* **[MODIFY]** `docker-compose.yml` — Qdrant + FastAPI 双服务容器编排定义
* **[MODIFY]** `src/` (全量 Python 文件) — 移除 `print` 升级为标准 `logging` 输出
* **[MODIFY]** `config.py` 与 `.env` — 增加 `LOG_LEVEL` 和 `LOG_FILE_PATH` 配置项。
