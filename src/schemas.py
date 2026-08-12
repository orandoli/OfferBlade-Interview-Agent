"""
schemas.py — API 请求/响应数据模型
"""

from pydantic import BaseModel, Field


# ===== 问答 =====

class AskRequest(BaseModel):
    """问答请求"""
    question: str = Field(..., description="面试问题", min_length=1, max_length=2000)
    code: str | None = Field(None, description="粘贴的代码段，用于代码分析或 debug")
    file_context: str | None = Field(None, description="上传文件的解析文本，作为附加上下文")
    file_name: str | None = Field(None, description="上传文件的文件名")
    session_id: str = Field(default="default", description="会话ID，用于多轮对话隔离")
    category: str | None = Field(None, description="知识库分类过滤（如'数据库'、'Java基础'等）")
    answer_style: str = Field(default="detailed", description="回答风格: concise(简洁) / detailed(详尽) / bullet(列表)")
    stream: bool = Field(default=True, description="是否流式输出")
    sources_only: bool = Field(default=False, description="是否开启仅检索文档模式，开启则跳过 LLM 生成")


class SourceDetail(BaseModel):
    """引用来源详情"""
    source: str = Field(..., description="来源文件名")
    snippet: str = Field("", description="相关段落摘要（前150字符）")
    category: str = Field("", description="所属分类")


class AskResponse(BaseModel):
    """问答响应（非流式）"""
    answer: str = Field(..., description="回答内容")
    sources: list[SourceDetail] = Field(default_factory=list, description="参考来源详情")
    rewritten_query: str | None = Field(None, description="改写后的查询（如有）")
    chat_rounds: int = Field(0, description="当前会话对话轮数")
    confidence: float = Field(1.0, description="答案可信度评分 (0~1)")
    confidence_label: str = Field("high", description="可信度标签: high / medium / low")
    confidence_warning: str | None = Field(None, description="低可信度时的风险提示")
    context: str | None = Field(None, description="检索到的原始参考资料文本（用于评估与调试）")
    auto_category: str | None = Field(None, description="后台自动判定的分类（如有）")


# ===== 知识库管理 =====

class IngestRequest(BaseModel):
    """知识库构建请求"""
    rebuild: bool = Field(default=False, description="是否全量重建（否则增量）")


class IngestResponse(BaseModel):
    """知识库构建响应"""
    status: str
    message: str
    chunks_count: int = 0


class CrawlRequest(BaseModel):
    """爬虫请求"""
    sources: list[dict] | None = Field(None, description="自定义爬取源（为空则使用默认配置）")


class CrawlResponse(BaseModel):
    """爬虫响应"""
    status: str
    message: str


# ===== 会话管理 =====

class SessionResponse(BaseModel):
    """会话信息"""
    session_id: str
    chat_rounds: int
    messages: list[dict] = Field(default_factory=list)


class ClearSessionResponse(BaseModel):
    """清除会话响应"""
    status: str
    session_id: str
    message: str


# ===== 健康检查 =====

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    knowledge_base_ready: bool
    features: dict


# ===== 知识库分类 =====

class CategoriesResponse(BaseModel):
    """知识库分类列表"""
    categories: list[str] = Field(default_factory=list, description="可用的分类标签列表")
    total: int = Field(0, description="分类总数")


# ===== 模拟面试 =====

class InterviewGenerateRequest(BaseModel):
    """生成面试题请求"""
    category: str | None = Field(None, description="指定分类（为空则随机）")
    count: int = Field(default=5, description="生成题目数量", ge=1, le=20)
    difficulty: str = Field(default="medium", description="难度: easy / medium / hard")


class InterviewQuestion(BaseModel):
    """单道面试题"""
    id: int = Field(..., description="题目序号")
    question: str = Field(..., description="面试题内容")
    category: str = Field("", description="所属分类")
    difficulty: str = Field("medium", description="难度")
    key_points: list[str] = Field(default_factory=list, description="参考考点提示")


class InterviewGenerateResponse(BaseModel):
    """生成面试题响应"""
    questions: list[InterviewQuestion] = Field(default_factory=list)
    total: int = Field(0)


class InterviewEvaluateRequest(BaseModel):
    """评估用户回答请求"""
    question: str = Field(..., description="面试题", min_length=1)
    answer: str = Field(..., description="用户的回答", min_length=1)
    category: str | None = Field(None, description="所属分类")


class InterviewEvaluateResponse(BaseModel):
    """评估用户回答响应"""
    score: int = Field(..., description="评分 (0-100)")
    level: str = Field(..., description="评级: excellent / good / fair / poor")
    feedback: str = Field(..., description="详细点评")
    strengths: list[str] = Field(default_factory=list, description="回答亮点")
    improvements: list[str] = Field(default_factory=list, description="改进建议")
    reference_answer: str = Field("", description="参考答案摘要")


# ===== AI 知识点归纳与学习建议 =====

class KnowledgeSummaryRequest(BaseModel):
    """考点归纳请求"""
    question: str = Field(..., description="面试提问内容", min_length=1)
    category: str | None = Field(None, description="提问所属分类")


class KnowledgeSummaryResponse(BaseModel):
    """考点归纳响应"""
    core_points: list[str] = Field(..., description="核心考点列表")
    related_topics: list[str] = Field(..., description="关联知识点列表")
    difficulty_analysis: str = Field(..., description="该知识点的面试难度和出现频率分析")
    study_suggestion: str = Field(..., description="针对性学习建议")

