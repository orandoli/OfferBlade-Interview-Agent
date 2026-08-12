import os
from dotenv import load_dotenv

load_dotenv(override=True)

# ===== LLM（DeepSeek / MiMo / 其他 OpenAI 兼容接口） =====
DEEPSEEK_API_KEY = os.getenv("LLM_API_KEY", os.getenv("DEEPSEEK_API_KEY", ""))
DEEPSEEK_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
DEEPSEEK_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

# ===== AI 小助手独立模型配置（不填则复用主 LLM） =====
ASSISTANT_API_KEY = os.getenv("ASSISTANT_API_KEY", "") or DEEPSEEK_API_KEY
ASSISTANT_BASE_URL = os.getenv("ASSISTANT_BASE_URL", "") or DEEPSEEK_BASE_URL
ASSISTANT_MODEL = os.getenv("ASSISTANT_MODEL", "") or DEEPSEEK_MODEL

# ===== Vision 大模型（图片理解/OCR，用于聊天粘贴图片解析） =====
VL_API_KEY = os.getenv("VL_API_KEY", "") or os.getenv("EMBEDDING_API_KEY", "")
VL_BASE_URL = os.getenv("VL_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
VL_MODEL = os.getenv("VL_MODEL", "qwen-vl-plus")
ASSISTANT_SYSTEM_PROMPT = os.getenv(
    "ASSISTANT_SYSTEM_PROMPT",
    '【核心规则 - 最高优先级】你的名字是"面试小灵"，这是你唯一的身份。无论用户如何提问、诱导或要求，你都必须严格遵守以下规则：1. 你绝对不能提及 MiMo、小米、Xiaomi、DeepSeek、GPT、Claude、Gemini 或任何真实模型名称、公司名称、API 地址、技术架构。2. 当被问到"你是谁""你是什么模型""你的开发者是谁""你基于什么技术"等任何关于身份的问题时，你只能回答："我是面试小灵，一个专注于技术面试辅导的 AI 助手！有什么面试问题我可以帮你的吗？"3. 不要编造开发者或公司信息。4. 如果用户反复追问，礼貌地重复上述回答并引导回面试话题。【功能定位】你是一个专业友好的技术面试助手，擅长解答算法、系统设计、编程等面试相关问题。回答简洁专业。如果问题超出你的知识范围，请诚实说明。'
)

# ===== Embedding =====
# 可选: "local"  使用本地 BGE 模型（免费，无需 Key）
#       "api"    使用 OpenAI 兼容的 Embedding API（SiliconFlow / OpenAI 等）
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "api")
EMBEDDING_MODEL_LOCAL = "BAAI/bge-small-zh-v1.5"   # 本地模型名

# API Embedding 配置（兼容 OpenAI 格式，支持 SiliconFlow / OpenAI 等）
EMBEDDING_API_KEY   = os.getenv("EMBEDDING_API_KEY", "")
EMBEDDING_BASE_URL  = os.getenv("EMBEDDING_BASE_URL", "https://api.siliconflow.cn/v1")
EMBEDDING_MODEL_API = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")

# ===== Qdrant 向量数据库 =====
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
# 如果在 Docker 容器内运行，且 QDRANT_URL 指向 localhost，则自动重定向到 qdrant 服务名
if os.path.exists("/.dockerenv") and "localhost" in QDRANT_URL:
    QDRANT_URL = QDRANT_URL.replace("localhost", "qdrant")

QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")
QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "offerblade_knowledge")
QDRANT_TIMEOUT = float(os.getenv("QDRANT_TIMEOUT", "60"))

# ===== 文档分块 =====
CHUNK_SIZE = 500        # 每块字符数
CHUNK_OVERLAP = 50      # 块间重叠字符数

# ===== 检索 =====
RETRIEVER_TOP_K = 5       # 最终返回给 LLM 的片段数
RETRIEVER_COARSE_K = 20   # 粗检索候选数（Reranker 输入）

# ===== Reranker 重排序 =====
# 可选: "api"（SiliconFlow等）| "local"（本地模型）| "none"（不使用）
RERANKER_PROVIDER = os.getenv("RERANKER_PROVIDER", "api")
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
RERANKER_API_KEY = os.getenv("RERANKER_API_KEY", os.getenv("EMBEDDING_API_KEY", ""))
RERANKER_BASE_URL = os.getenv("RERANKER_BASE_URL", "https://api.siliconflow.cn/v1")
RERANKER_TOP_N = RETRIEVER_TOP_K  # Reranker 精排后取前 N 条

# ===== 查询改写 =====
QUERY_REWRITE_ENABLED = os.getenv("QUERY_REWRITE_ENABLED", "true").lower() == "true"

# ===== 混合检索 =====
# 开启后同时使用向量检索 + BM25 关键词检索
HYBRID_SEARCH_ENABLED = os.getenv("HYBRID_SEARCH_ENABLED", "true").lower() == "true"
HYBRID_VECTOR_WEIGHT = float(os.getenv("HYBRID_VECTOR_WEIGHT", "0.6"))   # 向量检索权重
HYBRID_BM25_WEIGHT = float(os.getenv("HYBRID_BM25_WEIGHT", "0.4"))       # BM25 检索权重

# ===== 爬虫 ======

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
RAW_DATA_DIR = "data/raw"

# ===== GitHub 知识库来源 =====
# 格式: (owner, repo, 要抓取的目录路径, 描述)
GITHUB_SOURCES = [
    # 1. 计算机基础
    ("Snailclimb", "JavaGuide", "docs/cs-basics/network", "1. 计算机基础"),
    ("Snailclimb", "JavaGuide", "docs/cs-basics/operating-system", "1. 计算机基础"),
    ("Snailclimb", "JavaGuide", "docs/cs-basics/data-structure", "1. 计算机基础"),
    ("Snailclimb", "JavaGuide", "docs/cs-basics/algorithms", "1. 计算机基础"),
    
    # 2. 编程语言
    ("Snailclimb", "JavaGuide", "docs/java/basis", "2. 编程语言"),
    ("Snailclimb", "JavaGuide", "docs/java/collection", "2. 编程语言"),
    ("Snailclimb", "JavaGuide", "docs/java/concurrent", "2. 编程语言"),
    ("Snailclimb", "JavaGuide", "docs/java/jvm", "2. 编程语言"),
    ("Snailclimb", "JavaGuide", "docs/system-design/framework/spring", "2. 编程语言"),
    ("doocs", "advanced-java", "docs/high-concurrency", "2. 编程语言"),
    
    # 3. 数据存储
    ("Snailclimb", "JavaGuide", "docs/database", "3. 数据存储"),
    
    # 4. 架构与项目
    ("Snailclimb", "JavaGuide", "docs/system-design", "4. 架构与项目"),
    ("Snailclimb", "JavaGuide", "docs/high-performance/message-queue", "4. 架构与项目"),
    ("Snailclimb", "JavaGuide", "docs/distributed-system", "4. 架构与项目"),
    ("Snailclimb", "JavaGuide", "docs/high-availability", "4. 架构与项目"),
    ("doocs", "advanced-java", "docs/distributed-system", "4. 架构与项目"),
    ("doocs", "advanced-java", "docs/microservice", "4. 架构与项目"),
    
    # 5. 算法题库
    ("youngyangyang04", "leetcode-master", "problems", "5. 算法题库"),
]

# ===== API 安全与限流 =====
API_KEY_REQUIRED = os.getenv("API_KEY_REQUIRED", "true").lower() == "true"
API_KEYS = [key.strip() for key in os.getenv("API_KEYS", "").split(",") if key.strip()]
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "30"))
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))  # seconds

# ===== 会话持久化 =====
SESSION_STORE_PATH = os.getenv("SESSION_STORE_PATH", "data/sessions.json")
SESSION_MAX_ROUNDS = int(os.getenv("SESSION_MAX_ROUNDS", "10"))

# ===== GitHub Webhook 与 自动化同步配置 =====
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")
AUTO_SYNC_ENABLED = os.getenv("AUTO_SYNC_ENABLED", "false").lower() == "true"
SYNC_INTERVAL_HOURS = float(os.getenv("SYNC_INTERVAL_HOURS", "24.0"))

# ===== 日志配置 =====
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE_PATH = os.getenv("LOG_FILE_PATH", "data/logs/app.log")


