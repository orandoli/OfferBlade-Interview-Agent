# ⚔️ OfferBlade — 剑指 Offer 智能技术面试辅导系统

<p align="center">
  <strong>基于 Agent Workflow 与 Hybrid RAG 的全栈 AI 面试助手</strong>
</p>

<p align="center">
  Python 3.10+ · FastAPI · LangChain · Qdrant · BM25 · BGE-Reranker · DeepSeek / Qwen · Qwen-VL · SSE · Canvas
</p>

---

## 🌟 核心特性

- **Hybrid RAG 混合检索**：向量检索 (Qdrant) + BM25 关键词检索 + BGE-Reranker 重排序，三级流水线大幅提升检索精度
- **Evaluator-Optimizer 异步评估**：先流式输出回答，后台异步 LLM 质检打分，低于 7 分自动生成补充卡片
- **四级低置信度兜底**：知识库应答 → 查询改写重试 → DuckDuckGo 联网搜索 → 低置信度免责标注
- **多模态 OCR 理解**：支持图片粘贴 / 文件上传，通过 Qwen-VL 视觉大模型解析算法题截图与手写代码
- **动态主题背景**：代码雨 (Matrix Rain)、星空 (Starfield)、粒子网络 (Particle Network)、渐变波 (Gradient Wave) 多种 Canvas 动画可切换
- **多语言代码选项卡**：算法题自动输出 Python / Java / Go / C++ 四种语言实现
- **学习进度大屏**：内置折线图与雷达图数据看板，分析知识盲区与面试得分趋势
- **高可用容灾**：Qdrant 远程挂载异常时零打扰自动切本地文件存储，Embedding 磁盘缓存节省 99% API 费用

---

## 🚀 快速启动（Docker Compose 一键部署）

### 1. 前置要求

确保已安装 [Docker Desktop](https://www.docker.com/products/docker-desktop/)。

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的 API Key
```

需要配置的核心 Key：

| 变量名 | 用途 | 获取方式 |
|--------|------|---------|
| `LLM_API_KEY` | 主 LLM (DeepSeek / Qwen) | [DeepSeek](https://platform.deepseek.com/) 或 [阿里云百炼](https://dashscope.console.aliyun.com/) |
| `EMBEDDING_API_KEY` | 向量化模型 | [SiliconFlow](https://siliconflow.cn/) 或 阿里云百炼 |
| `RERANKER_API_KEY` | 重排序模型 (可选) | SiliconFlow 或 阿里云百炼 |

### 3. 构建并启动

```bash
docker compose up --build -d
```

浏览器打开 [http://localhost:8000](http://localhost:8000) 即可使用！

### 4. 初始化知识库

```bash
docker compose exec web-api python main.py --rebuild
```

---

## 🛠️ 本地开发模式

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env

# 启动向量数据库 (可选，不启动会自动降级到本地文件存储)
docker compose up -d qdrant

# 构建知识库
python main.py --rebuild

# 启动服务
python -m uvicorn src.api:app --reload --host 0.0.0.0 --port 8000
```

---

## 📂 项目结构

```
OfferBlade/
├── config.py                # 全局配置（从 .env 读取）
├── main.py                  # CLI 入口 & 知识库构建
├── requirements.txt         # Python 依赖
├── Dockerfile               # 多阶段构建镜像
├── docker-compose.yml       # Qdrant + Web API 编排
├── .env.example             # 环境变量模板（不含真实密钥）
│
├── src/
│   ├── api.py               # FastAPI 路由 & SSE 流式接口
│   ├── chain.py             # RAG 链组装、查询改写、置信度评估、Evaluator-Optimizer
│   ├── schemas.py           # Pydantic 请求/响应模型
│   ├── ingest.py            # 知识库文档向量化入库
│   ├── vectorstore.py       # Qdrant 向量数据库驱动（含 Auto Fallback）
│   ├── hybrid_retriever.py  # 混合检索器 (BM25 + 向量融合)
│   ├── reranker.py          # BGE-Reranker 精排
│   ├── doc_loader.py        # 多格式文档解析器
│   ├── progress_tracker.py  # 学习进度与评分
│   └── static/              # 前端 SPA (HTML / CSS / JS)
│       ├── index.html
│       ├── style.css
│       └── app.js
│
├── data/
│   └── raw/                 # 知识库原始文档（按分类目录组织）
│
└── tests/                   # 单元测试与评测数据集
```

---

## 🧪 测试

```bash
# Docker 环境
docker compose exec web-api python -m pytest

# 本地环境
python -m pytest

# RAG 效果评测 (LLM-as-a-Judge)
python eval.py
```

---

## 🔧 支持的 LLM 模型

本系统兼容所有 OpenAI API 格式的大模型接口，只需在 `.env` 中修改三行配置即可无缝切换：

- **DeepSeek** (deepseek-chat / deepseek-reasoner)
- **阿里云百炼** (qwen-plus / qwen-max / qwen-turbo)
- **SiliconFlow** (各类开源模型)
- **OpenAI** (gpt-4o / gpt-4o-mini)
- **其他 OpenAI 兼容接口**

---

## 📄 License

MIT License

