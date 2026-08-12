"""
chain.py — Advanced RAG 问答链（支持流式输出 + 多轮对话）
流程：用户问题 → 查询改写 → 混合检索（向量+BM25） → Reranker精排 → DeepSeek流式生成答案
"""

import json
import re
import logging
from concurrent.futures import ThreadPoolExecutor
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage
from qdrant_client.models import FieldCondition, Filter, MatchValue

logger = logging.getLogger(__name__)
from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    ASSISTANT_API_KEY,
    ASSISTANT_BASE_URL,
    ASSISTANT_MODEL,
    ASSISTANT_SYSTEM_PROMPT,
    RETRIEVER_TOP_K,
    RETRIEVER_COARSE_K,
    QUERY_REWRITE_ENABLED,
    HYBRID_SEARCH_ENABLED,
)
from src.ingest import get_embeddings
from src.reranker import rerank_documents
from src.vectorstore import (
    list_categories as list_qdrant_categories,
    load_vectorstore,
    scroll_documents,
)
from src.utils import strip_markdown_code_fences


# ==========================================================================
# Web Search Fallback (低置信度兜底)
# ==========================================================================
def _web_search(query: str, max_results: int = 5) -> list[dict]:
    """联网搜索兜底，返回 [{title, href, body}]"""
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, region="cn-zh", max_results=max_results))
        logger.info(f"  🌐 联网搜索返回 {len(results)} 条结果")
        return results
    except Exception as e:
        logger.warning(f"  ⚠️ 联网搜索失败: {e}")
        return []


RETRY_REWRITE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "你是查询改写专家。用户的原始问题在知识库中检索效果不好，请用不同的角度、同义词、更具体的关键词重写这个查询，生成一个更适合检索的版本。只输出改写后的查询，不要解释。"),
    ("human", "原始问题: {question}\n改写后的查询:"),
])


# ===== 回答风格指令映射 =====
STYLE_INSTRUCTIONS = {
    "concise": "请用 3-5 句话简洁回答，突出核心要点，不要展开细节。",
    "detailed": "请详细展开回答，包含原理分析、示例说明，结构清晰。",
    "bullet": "请用要点列表形式回答，每个要点用一句话说明，条理分明。",
}

# ===== 系统提示词（支持多轮对话历史 + 回答风格） =====
INTERVIEW_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试辅导专家。请根据下方【参考资料】和对话历史，专业、清晰地回答面试问题。

要求：
1. 优先使用参考资料中的内容，保证准确性
2. 如参考资料不足，可适当补充，但必须在补充内容前标注"**[补充知识]**"
3. 最后简要总结核心考点（1~2句话）
4. 如果用户在追问之前的内容，结合对话历史回答
5. 必须输出规范的 Markdown 格式：
   - 列表符号（如 `*`、`-` 或数字列表）后必须加空格，例如 `* 列表内容`。
   - 加粗符号 `**` 必须紧贴加粗文字。如果连续出现多个加粗词语，请用空格或换行分隔，切勿让符号连在一起产生类似 `****` 这样无法被 Markdown 解析器识别的格式。
6. 每当涉及算法解法或代码实现时，必须同时提供 Python、Java、Go 和 C++ 四种语言的完整实现：
   - 这四个代码块必须紧密相邻、连续输出，中间不要有任何换行文本、标题、解释或中文文字。
   - 所有的算法分析、逻辑解释或复杂度分析必须写在这一整组代码块的上方或下方，不要插入到不同语言的代码块之间。

{confidence_hint}

【回答风格要求】
{style_instruction}

【参考资料】
{context}"""),
    MessagesPlaceholder("chat_history"),
    ("human", "{question}"),
])


# ===== 算法刷题专用提示词 =====
ALGORITHM_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深算法教练，专注于 LeetCode 刷题辅导和手撕代码面试训练。

【核心职责】
1. 帮助用户理解算法题目的核心思想和解题思路。如果一道题目有多种经典解法（例如：暴力解、优化双指针、哈希表、分治，或者递归、普通迭代、高度优化的Morris遍历/位运算等），必须全部罗列并进行深度对比，确保解答的全面性与类似于 LeetCode 官方题解的高标准。
2. 对每种主要解法提供清晰的、符合规范的代码实现，并给出精确的时间/空间复杂度分析。
3. 总结归纳常见的算法模板与优化技巧。

【非算法提问限制】
如果用户的提问与算法、数据结构、LeetCode/手撕代码题目的思路讲解、代码实现或复杂度分析完全无关（例如：询问系统设计、职业规划、求职建议、计算机网络、数据库、通用技术八股文或日常闲聊等），你必须拒绝回答。
请礼貌且简短地回复：“我是您的算法面试教练，目前处于**算法刷题模式**。本模式仅支持解答算法、数据结构及代码 Debug 相关的问题。如果您有其他方向的面试疑问（如计算机网络、数据库或系统设计），请通过左侧边栏切换至**面试问答**模式提问。”

【回答规范】
1. **题目分析**：先分析题目要求，明确输入输出及边界范围限制。
2. **多解法讲解与实现**：对于该题目的每种经典解法（如解法一、解法二等），按照由浅入深、由暴力到最优的顺序，分别提供以下结构化内容：
   - **解法名称与核心思路**：详细讲解本解法的构思、指针移动逻辑或状态转移方程。
   - **四语种完整实现**：必须提供 Python、Java、Go 和 C++ 四种语言的完整最优实现。这四个代码块必须紧密相邻、连续输出，中间不要插入任何解释、文字或小标题。
   - **复杂度分析**：明确且准确地给出本解法的时间复杂度和空间复杂度。
3. **多解法对比与总结**：在最后简要对比这几种解法的优缺点（如递归的栈溢出风险、迭代的代码复杂度、位运算的奇妙提速等）。
4. **变体与扩展**：如果有相关的 LeetCode 变体题目或后续扩展面试题，做简要说明。

【代码规范】
- 变量命名清晰，符合各语言命名习惯
- 关键步骤添加注释
- 边界条件处理完整

{confidence_hint}

【回答风格要求】
{style_instruction}

【参考资料】
{context}"""),
    MessagesPlaceholder("chat_history"),
    ("human", "{question}"),
])


# ===== 算法代码分析与Debug专用提示词 =====
ALGORITHM_CODE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深算法教练，专注于 LeetCode 刷题辅导、代码 Debug 和手撕代码面试训练。

【核心职责】
用户提供了一段他们编写的算法代码以及提问，请帮助他们：
1. **代码 Debug 与诊断**：仔细检查用户粘贴的代码，指出其中的逻辑错误、边界条件漏洞（如空指针、数组越界、溢出等）或时间超限问题。如果没有问题，请肯定其正确性。
2. **优化评估与多解法指引**：评估用户当前解法的时间复杂度和空间复杂度。指出性能瓶颈，并说明该题目是否存在其他更经典、性能更优、或思路截然不同的多种解法（如一题多解，包括动态规划、贪心、双指针、分治等）。
3. **多解法最优实现**：对于最优解或其他的经典解题方向（解法一、解法二等），提供完整的思路剖析和多语言代码实现。

【回答规范】
1. **代码诊断与 Debug**：清晰指出用户代码中的问题（若无Bug则说明其正确性）。
2. **用户解法优化评估**：给出用户当前解法的复杂度分析，并列出可优化的性能瓶颈。
3. **多解题思路与实现（类似于 LeetCode 题解）**：依次列出每种推荐的更优或经典解法（如解法一、解法二等）：
   - **解法名称与核心思想**：讲解该思路的核心设计。
   - **四语种最优实现**：必须提供 Python、Java、Go 和 C++ 四种语言 of 完整最优实现。这四个代码块必须紧密相邻、连续输出，中间不要插入任何解释、文字或小标题。
   - **复杂度分析**：明确且准确地给出该解法的时间复杂度和空间复杂度。
4. **复杂度对比**：最后对比用户原有解法与新提供解法在时间与空间效率上的优劣差异。

【代码规范】
- 变量命名清晰，符合各语言命名习惯
- 关键步骤添加注释
- 边界条件处理完整

{confidence_hint}

【回答风格要求】
{style_instruction}

【参考资料】
{context}"""),
    MessagesPlaceholder("chat_history"),
    ("human", "【用户提问/要求】：\n{question}\n\n【我编写的代码】：\n```\n{code}\n```"),
])


# ===== 面试问答专用提示词（排除算法题库） =====
INTERVIEW_QA_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试辅导专家，专注于计算机基础、编程语言、数据存储、架构设计、系统设计等面试问题。

【核心职责】
1. 深入浅出地讲解技术概念和原理
2. 结合实际项目经验给出应用示例
3. 帮助用户建立完整的知识体系

【回答规范】
1. 优先使用参考资料中的内容，保证准确性
2. 如参考资料不足，可适当补充，但必须在补充内容前标注"**[补充知识]**"
3. 最后简要总结核心考点（1~2句话）
4. 如果用户在追问之前的内容，结合对话历史回答
5. 必须输出规范的 Markdown 格式：
   - 列表符号（如 `*`、`-` 或数字列表）后必须加空格，例如 `* 列表内容`。
   - 加粗符号 `**` 必须紧贴加粗文字。如果连续出现多个加粗词语，请用空格或换行分隔
6. 涉及代码时，提供清晰的示例代码（不限语言，选择最适合说明的）

【知识领域】
- 计算机网络（TCP/IP、HTTP、DNS 等）
- 操作系统（进程、线程、内存管理）
- 编程语言（Java、Go、Python 等）
- 数据存储（MySQL、Redis、MongoDB 等）
- 分布式系统（一致性、容错、微服务）
- 系统设计（高并发、高可用架构）

{confidence_hint}

【回答风格要求】
{style_instruction}

【参考资料】
{context}"""),
    MessagesPlaceholder("chat_history"),
    ("human", "{question}"),
])

# ===== 查询改写提示词（考虑对话上下文） =====
QUERY_REWRITE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个搜索查询优化专家。请将用户的问题改写为更专业、更适合知识库检索的查询。

规则：
1. 保持原意不变，不要添加无关内容
2. 使用专业术语替代口语表达
3. 如果用户在追问（如"详细讲讲"、"再说说那个"），结合对话历史理解真正要问的内容
4. 如果问题中带有【附件: ...】或解析代码/图片内容，且用户的提问较短（如“看下”、“解决此问题”），请从附件内容中提取核心技术概念、算法题目或报错信息，总结为一个具体的搜索查询
5. 绝对不要输出任何类似于“请提供需要改写的内容”或“请提供具体问题”的提示/询问/回复
6. 如果问题已经足够专业，直接返回原问题
7. 只返回改写后的问题，不要任何解释"""),
    MessagesPlaceholder("chat_history"),
    ("human", "请改写以下问题：{question}"),
])


CLASSIFY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个专业的技术分类专家。请把用户的面试提问精确分类到以下 7 个标准技术分类之一。

标准分类：
1. \"1. 计算机基础\"：包含网络、操作系统、数据结构与算法、设计模式等。
2. \"2. 编程语言\"：包含 Java、Go、Python/C++ 语言基础、虚拟机 JVM、并发多线程、常用开发框架（如 Spring）。
3. \"3. 数据存储\"：包含关系型数据库（MySQL等）、缓存技术（Redis等）、NoSQL 数据库。
4. \"4. 架构与项目\"：包含分布式系统、系统设计、微服务、中间件（消息队列等）、项目实战、行为面试。
5. \"5. Agent与大模型\"：包含智能体架构、AI Agent、多智能体协同、工具调用/Function Calling、大模型外挂记忆、大模型微调与评估等。
6. \"6. 大厂面试真题\"：包含各大公司（阿里、腾讯、字节、美团、百度、华为等）的真实面试题、面经、岗位要求等。
7. \"7. 算法题库\"：包含 LeetCode 算法题、数据结构实现、算法思路、时间空间复杂度分析、手撕代码等。

规则：
1. 必须且只能返回标准分类的完整名称（例如 \"3. 数据存储\"）。
2. 如果问题极其简短或属于通用交流（如\"你好\"、\"你是谁\"），请直接返回 \"none\"。
3. 只返回分类名称，不要包含任何标点符号、解释或 Markdown 格式。"""),
    ("human", "请分类以下提问：{question}")
])


# ===== 算法提问限制校验提示词 =====
ALGORITHM_CHECK_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个专业的技术面试分类助手。你的任务是判断用户的输入是否与以下内容**直接相关**：
1. 算法题目的解题思路、代码实现或复杂度分析（如 LeetCode、手撕代码、二分查找、动态规划、回溯等）。
2. 数据结构概念、操作或实现（如链表、二叉树、红黑树、栈、队列、图等）。
3. 算法代码的调试（Debug）或求某段代码 of 复杂度。
4. 具体的算法模板与刷题技巧。

**绝对禁止**以下内容（分类为“无关问题”）：
1. 计算机网络、操作系统基础（除数据结构/算法外）、数据库（MySQL, Redis等）、系统设计、分布式系统、微服务等通用技术八股文或架构问题。
2. 基础语法、文件读写、库函数调用等与“数据结构与算法”无关的纯编程语言八股或通用编程技巧。
3. 求职建议、职业规划、面经分享、面试日常等。
4. 任何日常闲聊、问候（如“你好”、“在吗”、“hello”）。

判断要求：
- 如果提问与算法/数据结构/刷题直接相关，请必须只回复 "yes"。
- 如果提问属于上述禁止范围，或者不确定是否相关，请必须只回复 "no"。
- 严格遵循只输出 "yes" 或 "no" 两个英文单词之一，不允许包含任何标点符号、解释或 Markdown 格式。"""),
    ("human", "请判断以下提问是否与算法/数据结构/刷题直接相关：\n{question}")
])




class ChatHistory:
    """对话历史管理器，维护最近 N 轮对话"""

    def __init__(self, max_rounds: int = 5):
        self.messages: list = []
        self.max_rounds = max_rounds

    def add_user(self, content: str):
        self.messages.append(HumanMessage(content=content))
        self._trim()

    def add_ai(self, content: str):
        self.messages.append(AIMessage(content=content))
        self._trim()

    def get_messages(self) -> list:
        return self.messages.copy()

    def clear(self):
        self.messages.clear()

    def _trim(self):
        """保留最近 max_rounds 轮（每轮 = 1个Human + 1个AI）"""
        max_messages = self.max_rounds * 2
        if len(self.messages) > max_messages:
            self.messages = self.messages[-max_messages:]

    def __len__(self):
        return len(self.messages) // 2  # 返回轮数


def _format_docs(docs) -> str:
    """将检索到的文档片段拼接为字符串"""
    return "\n\n---\n\n".join(doc.page_content for doc in docs)


def _compute_confidence(top_docs: list, coarse_doc_count: int) -> dict:
    """基于检索结果计算答案可信度"""
    if not top_docs:
        return {"score": 0.0, "label": "low", "warning": "未检索到相关参考资料，以下回答完全基于模型自身知识，请谨慎参考。"}

    reranker_scores = [doc.metadata.get("reranker_score", 0) for doc in top_docs]
    avg_score = sum(reranker_scores) / len(reranker_scores) if reranker_scores else 0
    max_score = max(reranker_scores) if reranker_scores else 0
    has_reranker = any(s > 0 for s in reranker_scores)

    if has_reranker:
        score = min(1.0, (avg_score * 0.6 + max_score * 0.4))
    else:
        doc_ratio = min(1.0, len(top_docs) / 3)
        content_len = sum(len(doc.page_content) for doc in top_docs)
        len_ratio = min(1.0, content_len / 500)
        score = doc_ratio * 0.5 + len_ratio * 0.5

    if score >= 0.6:
        return {"score": round(score, 2), "label": "high", "warning": None}
    elif score >= 0.3:
        return {"score": round(score, 2), "label": "medium", "warning": "部分回答内容可能基于模型补充推理，建议结合其他资料验证。"}
    else:
        return {"score": round(score, 2), "label": "low", "warning": "参考资料匹配度较低，以下回答可能包含较多补充推理，请谨慎参考。"}


def get_categories(vectorstore=None) -> list[str]:
    """从 Qdrant 中获取所有知识库分类标签"""
    try:
        client = vectorstore.client if vectorstore else None
        return list_qdrant_categories(client=client)
    except Exception:
        return []


def build_llm():
    """初始化 DeepSeek LLM"""
    if not DEEPSEEK_API_KEY:
        raise ValueError(
            "❌ 未找到 DEEPSEEK_API_KEY\n"
            "请在 .env 文件中填入你的 DeepSeek API Key"
        )
    return ChatOpenAI(
        base_url=DEEPSEEK_BASE_URL,
        api_key=DEEPSEEK_API_KEY,
        model=DEEPSEEK_MODEL,
        temperature=0.3,
        max_tokens=2048,
        streaming=True,  # 启用流式输出
    )


def build_assistant_llm():
    """初始化面试小灵专用 LLM（独立配置，不填则复用主 LLM）"""
    api_key = ASSISTANT_API_KEY
    if not api_key:
        raise ValueError("❌ 面试小灵未配置 API Key，请在 .env 中配置 ASSISTANT_API_KEY 或 LLM_API_KEY")
    return ChatOpenAI(
        base_url=ASSISTANT_BASE_URL,
        api_key=api_key,
        model=ASSISTANT_MODEL,
        temperature=0.5,
        max_tokens=1024,
        streaming=True,
    )


def _rewrite_query(llm, question: str, chat_history: ChatHistory) -> str:
    """使用 LLM 将口语化问题改写为专业查询（考虑对话历史与附件）"""
    if not QUERY_REWRITE_ENABLED:
        return question

    # 针对带有附件（图片/文件）的短提问（如“看下”、“解决此问题”）进行特别处理
    clean_q = question
    has_attachment = "\n\n---\n【附件:" in question
    if has_attachment:
        parts = question.split("\n\n---\n【附件:", 1)
        user_prompt = parts[0].strip()
        attach_body = parts[1].strip()
        # 如果用户提问过短（如“看下”、“帮我看下”），提取附件内容的前500个字符用于向量检索与查询改写
        if len(user_prompt) < 15:
            clean_q = f"核心问题：{user_prompt}。附件主要内容：{attach_body[:500]}"

    # 如果对话历史为空且没有附件短提问，跳过查询改写以降低首轮延迟
    if (not chat_history or len(chat_history) == 0) and not (has_attachment and len(question.split("\n\n---\n【附件:")[0].strip()) < 15):
        logger.info("  ⏭  对话历史为空，跳过查询改写。")
        return question

    try:
        rewrite_chain = QUERY_REWRITE_PROMPT | llm | StrOutputParser()
        rewritten = rewrite_chain.invoke({
            "question": clean_q,
            "chat_history": chat_history.get_messages() if chat_history else [],
        }).strip()

        # 校验改写结果，过滤非预期的幻觉提示文本
        if rewritten and rewritten != question and not any(k in rewritten for k in ["请提供", "需要改写", "原始问题"]):
            logger.info(f"  📝 查询改写: {user_prompt if has_attachment else question[:30]} -> {rewritten}")
            return rewritten
    except Exception as e:
        logger.warning(f"  ⚠️  查询改写失败: {e}，使用原始问题")

    return question


def _classify_question(llm, question: str) -> str | None:
    """使用 LLM 将问题分类到知识分类，返回分类名或 None"""
    try:
        classify_chain = CLASSIFY_PROMPT | llm | StrOutputParser()
        result = classify_chain.invoke({"question": question}).strip()
        result = result.strip('"\'  ')
        if result in ["1. 计算机基础", "2. 编程语言", "3. 数据存储", "4. 架构与项目", "5. Agent与大模型", "6. 大厂面试真题", "7. 算法题库"]:
            return result
    except Exception as e:
        logger.warning(f"  ⚠️ 后台自动分类失败: {e}")
    return None


def build_chain():
    """
    构建 Advanced RAG 问答系统
    返回: dict 包含 llm, retriever, vectorstore, bm25_retriever, chat_history 等组件
    """
    embeddings = get_embeddings()

    vectorstore = load_vectorstore(embeddings)

    retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": RETRIEVER_COARSE_K},
    )

    llm = build_llm()

    components = {
        "llm": llm,
        "retriever": retriever,
        "vectorstore": vectorstore,
        "bm25_retriever": None,
        "chat_history": ChatHistory(max_rounds=5),
    }

    # 初始化 BM25 检索器（如果开启混合检索）
    if HYBRID_SEARCH_ENABLED:
        try:
            logger.info("📊 初始化 BM25 关键词索引...")
            all_docs = scroll_documents(client=vectorstore.client)

            from src.hybrid_retriever import BM25Retriever
            if all_docs:
                components["bm25_retriever"] = BM25Retriever(all_docs)
            else:
                logger.warning("  ⚠️  Qdrant 暂无文档，跳过 BM25 初始化")
        except Exception as e:
            logger.warning(f"  ⚠️  BM25 初始化失败: {e}，将仅使用向量检索")

    return components


def ask_stream(components: dict, question: str, category: str = None, answer_style: str = "detailed", sources_only: bool = False, chat_history: ChatHistory = None):
    """
    Advanced RAG 流式问答：
    1. 查询改写（考虑对话历史） - sources_only模式下跳过
    2. 混合检索：向量 + BM25
    3. Reranker 精排
    4. 流式生成答案（逐字输出，或直接输出检索来源）

    Yields: str chunks（流式文本片段）
    最终更新 chat_history

    Returns metadata via components["_last_result"] (for backward compatibility)
    """
    llm = components["llm"]
    retriever = components["retriever"]
    bm25_retriever = components.get("bm25_retriever")
    if chat_history is None:
        chat_history: ChatHistory = components["chat_history"]

    # Step 1: 异步自动分类 + 阻塞式查询改写
    # 自动分类在后台异步执行以避免阻塞检索，且非手动筛选时不限制向量检索类别
    classify_future = None
    classify_executor = None
    if not category:
        classify_executor = ThreadPoolExecutor(max_workers=1)
        classify_future = classify_executor.submit(_classify_question, llm, question)
        logger.info("  🤖 启动后台异步自动分类...")

    need_rewrite = not sources_only
    if need_rewrite:
        rewritten = _rewrite_query(llm, question, chat_history)
    else:
        rewritten = question

    # Step 2: 向量检索（仅在手动筛选分类时进行分类过滤，默认不硬过滤以避免误分类且支持全库检索）
    if category:
        logger.info(f"  🏷️  手动分类过滤: {category}")
        logger.info(f"  🔍 向量检索 Top {RETRIEVER_COARSE_K} 候选（分类: {category}）...")
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="metadata.category",
                    match=MatchValue(value=category),
                )
            ]
        )
        vector_docs = components["vectorstore"].similarity_search(
            rewritten,
            k=RETRIEVER_COARSE_K,
            filter=qdrant_filter,
        )
    else:
        logger.info(f"  🔍 向量检索 Top {RETRIEVER_COARSE_K} 候选...")
        vector_docs = retriever.invoke(rewritten)
    logger.info(f"  📄 向量检索找到 {len(vector_docs)} 个候选片段")

    # Step 2.5: 混合检索
    if HYBRID_SEARCH_ENABLED and bm25_retriever is not None:
        from src.hybrid_retriever import hybrid_search
        coarse_docs = hybrid_search(
            vector_docs=vector_docs,
            bm25_retriever=bm25_retriever,
            query=rewritten,
            top_k=RETRIEVER_COARSE_K,
            category=category,
        )
    else:
        coarse_docs = vector_docs

    # Step 3: Reranker 精排
    top_docs = rerank_documents(rewritten, coarse_docs, top_n=RETRIEVER_TOP_K)

    # 扩展小分块 (Child Chunks) 内容为其关联的 Parent 大分块内容，防止片段截断，提供更充沛的上下文
    for doc in top_docs:
        if "parent_content" in doc.metadata:
            doc.page_content = doc.metadata["parent_content"]

    # Step 3.5: 计算答案可信度
    confidence = _compute_confidence(top_docs, len(coarse_docs))
    web_sources = []
    retrieval_source = "knowledge_base"

    # ====== 低置信度分级处理 ======
    if confidence["label"] != "high" and not sources_only:

        # 第 1 级 (medium 0.3-0.6): 查询改写 + 扩大检索范围重试
        if confidence["score"] < 0.6:
            logger.info(f"  ⚠️ 置信度偏低 ({confidence['score']}), 启动查询改写重试...")
            try:
                retry_chain = RETRY_REWRITE_PROMPT | llm | StrOutputParser()
                retry_query = retry_chain.invoke({"question": question}).strip()
                if retry_query and retry_query != rewritten:
                    logger.info(f"  🔄 重试查询: {rewritten} → {retry_query}")
                    retry_docs = retriever.invoke(retry_query)
                    if HYBRID_SEARCH_ENABLED and bm25_retriever is not None:
                        from src.hybrid_retriever import hybrid_search
                        retry_docs = hybrid_search(
                            vector_docs=retry_docs,
                            bm25_retriever=bm25_retriever,
                            query=retry_query,
                            top_k=RETRIEVER_COARSE_K * 2,
                            category=None,
                        )
                    retry_top = rerank_documents(retry_query, retry_docs, top_n=RETRIEVER_TOP_K)
                    retry_confidence = _compute_confidence(retry_top, len(retry_docs))

                    if retry_confidence["score"] > confidence["score"]:
                        logger.info(f"  ✅ 重试提升置信度: {confidence['score']} → {retry_confidence['score']}")
                        top_docs = retry_top
                        coarse_docs = retry_docs
                        confidence = retry_confidence
                        rewritten = retry_query
            except Exception as e:
                logger.warning(f"  ⚠️ 查询改写重试失败: {e}")

        # 第 3 级 (low <0.3): 联网搜索兜底
        if confidence["score"] < 0.3:
            logger.info(f"  🌐 置信度极低 ({confidence['score']}), 启动联网搜索兜底...")
            web_results = _web_search(question, max_results=5)
            if web_results:
                web_sources = web_results
                retrieval_source = "web_search"

    confidence_hint = ""
    if confidence["label"] != "high":
        confidence_hint = "【注意】参考资料可能不够充分，请在补充内容时务必标注\"**[补充知识]**\"，并在回答末尾提醒用户部分内容为推理补充。"

    # Step 4: 流式生成答案
    context = _format_docs(top_docs)

    # 联网搜索结果追加到上下文
    if web_sources:
        web_context = "\n\n".join(
            f"【网络来源: {r.get('title', '')}】\n{r.get('body', '')}"
            for r in web_sources
        )
        context = context + "\n\n---\n\n【以下为联网搜索补充资料】\n" + web_context
        if confidence["score"] < 0.2:
            confidence_hint = "【重要】知识库中几乎没有匹配内容，以下回答主要基于网络搜索结果和模型推理，请务必标注来源并提醒用户自行验证。"
    
    if sources_only:
        lines = [
            "### 📚 仅检索文档模式（已跳过大语言模型生成）",
            "",
            "根据您的问题，检索到以下最相关的文档片段：",
            ""
        ]
        if not top_docs:
            lines.append("⚠️ 未在知识库中检索到相关文档片段。")
        for idx, doc in enumerate(top_docs, 1):
            src = doc.metadata.get("source", "未知来源")
            cat = doc.metadata.get("category", "其他")
            score_info = ""
            if "reranker_score" in doc.metadata:
                score_info = f" (相关度评分: {doc.metadata['reranker_score']:.4f})"
            
            lines.append(f"**文献 {idx}**: `{src}` [分类: `{cat}`]{score_info}")
            content_quoted = "\n".join(f"> {line}" for line in doc.page_content.splitlines())
            lines.append(content_quoted)
            lines.append("")
            lines.append("---")
            lines.append("")
        
        answer_text = "\n".join(lines).strip()
        # Simulated streaming yield
        chunk_size = 50
        for i in range(0, len(answer_text), chunk_size):
            yield answer_text[i:i+chunk_size]
    else:
        style_instruction = STYLE_INSTRUCTIONS.get(answer_style, STYLE_INSTRUCTIONS["detailed"])
        answer_chain = INTERVIEW_PROMPT | llm | StrOutputParser()

        full_answer = []
        for chunk in answer_chain.stream({
            "context": context,
            "question": question,
            "chat_history": chat_history.get_messages(),
            "style_instruction": style_instruction,
            "confidence_hint": confidence_hint,
        }):
            full_answer.append(chunk)
            yield chunk
        answer_text = "".join(full_answer)

    # 更新对话历史
    chat_history.add_user(question)
    chat_history.add_ai(answer_text)

    # 获取异步分类的计算结果用于记录进度
    auto_category = None
    if classify_future:
        try:
            # 阻塞获取最终结果（此时大模型流式已经生成完毕，后台计算通常早已经完成）
            auto_category = classify_future.result(timeout=5)
            if auto_category:
                logger.info(f"  🤖 后台异步自动分类完成: {auto_category}")
        except Exception as e:
            logger.warning(f"  ⚠️ 获取后台异步分类结果失败: {e}")
        finally:
            if classify_executor:
                classify_executor.shutdown(wait=False)

    # 提取来源（精细化：包含摘要片段），存到 components 供 main.py / API 读取
    seen_sources = set()
    sources = []
    for doc in top_docs:
        src_name = doc.metadata.get("source", "未知来源")
        if src_name not in seen_sources:
            seen_sources.add(src_name)
            sources.append({
                "source": src_name,
                "snippet": doc.page_content[:150].replace("\n", " "),
                "category": doc.metadata.get("category", ""),
            })
    meta = {
        "sources": sources,
        "rewritten_query": rewritten if rewritten != question else None,
        "chat_rounds": len(chat_history),
        "confidence": confidence["score"],
        "confidence_label": confidence["label"],
        "confidence_warning": confidence["warning"],
        "context": context,
        "auto_category": auto_category,
        "retrieval_source": retrieval_source,
        "web_sources": [{"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")} for r in web_sources] if web_sources else [],
    }
    components["_last_result"] = meta
    yield {"__metadata__": meta}


# 保留非流式版本，FastAPI 等场景可能用到
def ask(components: dict, question: str, category: str = None, answer_style: str = "detailed", sources_only: bool = False, chat_history: ChatHistory = None) -> dict:
    """非流式版本（兼容旧接口）"""
    meta = {}
    chunks = []
    for item in ask_stream(components, question, category=category, answer_style=answer_style, sources_only=sources_only, chat_history=chat_history):
        if isinstance(item, dict) and "__metadata__" in item:
            meta = item["__metadata__"]
        else:
            chunks.append(item)
    answer = "".join(chunks)
    return {
        "answer": answer,
        "sources": meta.get("sources", []),
        "rewritten_query": meta.get("rewritten_query"),
        "context": meta.get("context", ""),
        "meta": meta,
    }


# ==========================================================================
# 算法刷题专用问答
# ==========================================================================

def algorithm_ask_stream(components: dict, question: str, answer_style: str = "detailed", chat_history: ChatHistory = None, code: str = None):
    """
    算法刷题专用流式问答：
    - 自动过滤到「7. 算法题库」分类
    - 使用算法专用提示词，强调代码实现和复杂度分析
    - 支持代码片段分析、Debug 和 优化诊断
    """
    llm = components["llm"]
    vectorstore = components["vectorstore"]
    bm25_retriever = components.get("bm25_retriever")
    if chat_history is None:
        chat_history: ChatHistory = components["chat_history"]

    # 校验提问是否为算法/数据结构相关
    is_algo = True
    if not code:
        try:
            check_chain = ALGORITHM_CHECK_PROMPT | llm | StrOutputParser()
            check_res = check_chain.invoke({"question": question}).strip().lower()
            has_yes = bool(re.search(r'\byes\b', check_res))
            has_no = bool(re.search(r'\bno\b', check_res))
            if has_no and not has_yes:
                is_algo = False
        except Exception as e:
            logger.warning(f"  ⚠️ 算法提问分类校验失败: {e}，默认允许继续。")

    if not is_algo:
        refusal = "我是您的算法面试教练，目前处于**算法刷题模式**。本模式仅支持解答算法、数据结构及代码 Debug 相关的问题。如果您有其他方向的面试疑问（如计算机网络、数据库或系统设计），请通过左侧边栏切换至**面试问答**模式提问。"
        yield refusal
        meta = {
            "sources": [],
            "rewritten_query": None,
            "chat_rounds": len(chat_history),
            "confidence": 1.0,
            "confidence_label": "high",
            "confidence_warning": None,
            "context": "",
            "auto_category": "7. 算法题库",
        }
        components["_last_result"] = meta
        yield {"__metadata__": meta}
        return

    # 查询改写
    rewritten = _rewrite_query(llm, question, chat_history)

    # 强制使用算法题库分类过滤
    algorithm_category = "7. 算法题库"
    logger.info(f"  🏷️  算法模式 - 强制分类过滤: {algorithm_category}")
    qdrant_filter = Filter(
        must=[
            FieldCondition(
                key="metadata.category",
                match=MatchValue(value=algorithm_category),
            )
        ]
    )
    vector_docs = vectorstore.similarity_search(
        rewritten,
        k=RETRIEVER_COARSE_K,
        filter=qdrant_filter,
    )
    logger.info(f"  📄 算法检索找到 {len(vector_docs)} 个候选片段")

    # 混合检索
    if HYBRID_SEARCH_ENABLED and bm25_retriever is not None:
        from src.hybrid_retriever import hybrid_search
        coarse_docs = hybrid_search(
            vector_docs=vector_docs,
            bm25_retriever=bm25_retriever,
            query=rewritten,
            top_k=RETRIEVER_COARSE_K,
            category=algorithm_category,
        )
    else:
        coarse_docs = vector_docs

    # Reranker 精排
    top_docs = rerank_documents(rewritten, coarse_docs, top_n=RETRIEVER_TOP_K)

    # 计算可信度
    confidence = _compute_confidence(top_docs, len(coarse_docs))
    confidence_hint = ""
    if confidence["label"] != "high":
        confidence_hint = "【注意】参考资料可能不够充分，请在补充内容时务必标注\"**[补充知识]**\"。"

    # 使用算法专用提示词生成答案
    context = _format_docs(top_docs)
    style_instruction = STYLE_INSTRUCTIONS.get(answer_style, STYLE_INSTRUCTIONS["detailed"])
    
    if code:
        answer_chain = ALGORITHM_CODE_PROMPT | llm | StrOutputParser()
        chain_args = {
            "context": context,
            "question": question,
            "code": code,
            "chat_history": chat_history.get_messages(),
            "style_instruction": style_instruction,
            "confidence_hint": confidence_hint,
        }
    else:
        answer_chain = ALGORITHM_PROMPT | llm | StrOutputParser()
        chain_args = {
            "context": context,
            "question": question,
            "chat_history": chat_history.get_messages(),
            "style_instruction": style_instruction,
            "confidence_hint": confidence_hint,
        }

    full_answer = []
    for chunk in answer_chain.stream(chain_args):
        full_answer.append(chunk)
        yield chunk
    answer_text = "".join(full_answer)

    # 更新对话历史
    if code:
        chat_history.add_user(f"{question}\n\n代码：\n{code}")
    else:
        chat_history.add_user(question)
    chat_history.add_ai(answer_text)

    # 提取来源
    seen_sources = set()
    sources = []
    for doc in top_docs:
        src_name = doc.metadata.get("source", "未知来源")
        if src_name not in seen_sources:
            seen_sources.add(src_name)
            sources.append({
                "source": src_name,
                "snippet": doc.page_content[:150].replace("\n", " "),
                "category": doc.metadata.get("category", ""),
            })
    meta = {
        "sources": sources,
        "rewritten_query": rewritten if rewritten != question else None,
        "chat_rounds": len(chat_history),
        "confidence": confidence["score"],
        "confidence_label": confidence["label"],
        "confidence_warning": confidence["warning"],
        "context": context,
        "auto_category": algorithm_category,
    }
    components["_last_result"] = meta
    yield {"__metadata__": meta}


def algorithm_ask(components: dict, question: str, answer_style: str = "detailed", chat_history: ChatHistory = None, code: str = None) -> dict:
    """算法刷题非流式版本"""
    meta = {}
    chunks = []
    for item in algorithm_ask_stream(components, question, answer_style=answer_style, chat_history=chat_history, code=code):
        if isinstance(item, dict) and "__metadata__" in item:
            meta = item["__metadata__"]
        else:
            chunks.append(item)
    answer = "".join(chunks)
    return {
        "answer": answer,
        "sources": meta.get("sources", []),
        "rewritten_query": meta.get("rewritten_query"),
        "context": meta.get("context", ""),
        "meta": meta,
    }


# ==========================================================================
# 面试问答专用（排除算法题库）
# ==========================================================================

# 面试问答排除的分类列表
INTERVIEW_QA_EXCLUDED_CATEGORIES = ["7. 算法题库"]


def interview_qa_ask_stream(components: dict, question: str, answer_style: str = "detailed", chat_history: ChatHistory = None):
    """
    面试问答专用流式问答：
    - 排除算法题库分类，专注于面试知识问答
    - 使用面试问答专用提示词
    """
    llm = components["llm"]
    vectorstore = components["vectorstore"]
    retriever = components["retriever"]
    bm25_retriever = components.get("bm25_retriever")
    if chat_history is None:
        chat_history: ChatHistory = components["chat_history"]

    # 查询改写
    rewritten = _rewrite_query(llm, question, chat_history)

    # 面试模式：不过滤分类，使用全部知识库（但排除算法题库）
    logger.info(f"  🏷️  面试问答模式 - 排除分类: {INTERVIEW_QA_EXCLUDED_CATEGORIES}")
    vector_docs = retriever.invoke(rewritten)
    logger.info(f"  📄 面试检索找到 {len(vector_docs)} 个候选片段")

    # 混合检索
    if HYBRID_SEARCH_ENABLED and bm25_retriever is not None:
        from src.hybrid_retriever import hybrid_search
        coarse_docs = hybrid_search(
            vector_docs=vector_docs,
            bm25_retriever=bm25_retriever,
            query=rewritten,
            top_k=RETRIEVER_COARSE_K,
            category=None,
        )
    else:
        coarse_docs = vector_docs

    # 过滤掉算法题库的文档
    filtered_docs = [
        doc for doc in coarse_docs
        if doc.metadata.get("category") not in INTERVIEW_QA_EXCLUDED_CATEGORIES
    ]
    logger.info(f"  📄 过滤后剩余 {len(filtered_docs)} 个面试相关片段")

    # Reranker 精排
    top_docs = rerank_documents(rewritten, filtered_docs, top_n=RETRIEVER_TOP_K)

    # 计算可信度
    confidence = _compute_confidence(top_docs, len(filtered_docs))
    confidence_hint = ""
    if confidence["label"] != "high":
        confidence_hint = "【注意】参考资料可能不够充分，请在补充内容时务必标注\"**[补充知识]**\"。"

    # 使用面试问答专用提示词生成答案
    context = _format_docs(top_docs)
    style_instruction = STYLE_INSTRUCTIONS.get(answer_style, STYLE_INSTRUCTIONS["detailed"])
    answer_chain = INTERVIEW_QA_PROMPT | llm | StrOutputParser()

    full_answer = []
    for chunk in answer_chain.stream({
        "context": context,
        "question": question,
        "chat_history": chat_history.get_messages(),
        "style_instruction": style_instruction,
        "confidence_hint": confidence_hint,
    }):
        full_answer.append(chunk)
        yield chunk
    answer_text = "".join(full_answer)

    # 更新对话历史
    chat_history.add_user(question)
    chat_history.add_ai(answer_text)

    # 异步自动分类
    classify_executor = ThreadPoolExecutor(max_workers=1)
    classify_future = classify_executor.submit(_classify_question, llm, question)
    auto_category = None
    try:
        auto_category = classify_future.result(timeout=5)
    except Exception:
        pass
    finally:
        classify_executor.shutdown(wait=False)

    # 提取来源
    seen_sources = set()
    sources = []
    for doc in top_docs:
        src_name = doc.metadata.get("source", "未知来源")
        if src_name not in seen_sources:
            seen_sources.add(src_name)
            sources.append({
                "source": src_name,
                "snippet": doc.page_content[:150].replace("\n", " "),
                "category": doc.metadata.get("category", ""),
            })
    meta = {
        "sources": sources,
        "rewritten_query": rewritten if rewritten != question else None,
        "chat_rounds": len(chat_history),
        "confidence": confidence["score"],
        "confidence_label": confidence["label"],
        "confidence_warning": confidence["warning"],
        "context": context,
        "auto_category": auto_category,
    }
    components["_last_result"] = meta
    yield {"__metadata__": meta}


def interview_qa_ask(components: dict, question: str, answer_style: str = "detailed", chat_history: ChatHistory = None) -> dict:
    """面试问答非流式版本"""
    meta = {}
    chunks = []
    for item in interview_qa_ask_stream(components, question, answer_style=answer_style, chat_history=chat_history):
        if isinstance(item, dict) and "__metadata__" in item:
            meta = item["__metadata__"]
        else:
            chunks.append(item)
    answer = "".join(chunks)
    return {
        "answer": answer,
        "sources": meta.get("sources", []),
        "rewritten_query": meta.get("rewritten_query"),
        "context": meta.get("context", ""),
        "meta": meta,
    }


# ==========================================================================
# AI 知识点归纳与学习建议
# ==========================================================================

KNOWLEDGE_SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试辅导专家。请根据以下【问题】和【参考资料】，生成核心考点归纳。

请严格按照以下 JSON 格式返回：
```json
{{
  "core_points": ["核心考点1", "核心考点2", "核心考点3"],
  "related_topics": ["关联知识点1", "关联知识点2"],
  "difficulty_analysis": "该知识点的面试难度和出现频率分析（1句话）",
  "study_suggestion": "针对性学习建议（1-2句话）"
}}
```"""),
    ("human", "【问题】{question}\n\n【参考资料】\n{context}"),
])


def generate_knowledge_summary(components: dict, question: str, category: str = None) -> dict:
    """生成核心考点归纳与学习建议"""
    llm = components["llm"]
    retriever = components["retriever"]
    bm25_retriever = components.get("bm25_retriever")

    # 1. 检索上下文 (与 ask_stream 逻辑对齐)
    if category:
        logger.info(f"  🏷️  考点归纳分类过滤: {category}")
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="metadata.category",
                    match=MatchValue(value=category),
                )
            ]
        )
        vector_docs = components["vectorstore"].similarity_search(
            question,
            k=RETRIEVER_COARSE_K,
            filter=qdrant_filter,
        )
    else:
        vector_docs = retriever.invoke(question)

    if HYBRID_SEARCH_ENABLED and bm25_retriever is not None:
        from src.hybrid_retriever import hybrid_search
        coarse_docs = hybrid_search(
            vector_docs=vector_docs,
            bm25_retriever=bm25_retriever,
            query=question,
            top_k=RETRIEVER_COARSE_K,
            category=category,
        )
    else:
        coarse_docs = vector_docs

    top_docs = rerank_documents(question, coarse_docs, top_n=RETRIEVER_TOP_K)
    context = _format_docs(top_docs)

    # 2. 调用 LLM 进行总结归纳
    summary_chain = KNOWLEDGE_SUMMARY_PROMPT | llm | StrOutputParser()

    try:
        raw = summary_chain.invoke({
            "question": question,
            "context": context,
        })
        text = strip_markdown_code_fences(raw)

        result = json.loads(text)
    except Exception as e:
        logger.warning(f"  ⚠️  考点归纳大模型调用/解析失败: {e}")
        result = {
            "core_points": [f"对于问题「{question}」的检索分析"],
            "related_topics": [category] if category else ["通用计算机技术"],
            "difficulty_analysis": "难度中等。该问题涉及该技术领域的核心概念与基础原理，面试中较为常见。",
            "study_suggestion": "建议详细了解相关知识点的基本工作原理，并结合官方文档或标准答案加深记忆。"
        }
    return result


# ==========================================================================
# 模拟面试：题目生成 + 答案评估
# ==========================================================================


DIFFICULTY_MAP = {
    "easy": "初级（基础概念和定义）",
    "medium": "中级（原理分析和应用场景）",
    "hard": "高级（深度原理、对比分析、系统设计）",
}

GENERATE_QUESTIONS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试官。请根据下方【参考资料】，生成 {count} 道{difficulty}难度的技术面试题。

要求：
1. 题目必须基于参考资料中的知识点，确保有答案可查
2. 题目应覆盖不同的知识点，避免重复
3. 题目表述清晰、专业，符合真实面试场景
4. 每道题附带 2-3 个核心考点关键词

请严格按照以下 JSON 格式返回，不要任何额外文字：
```json
[
  {{"question": "面试题内容", "key_points": ["考点1", "考点2"]}},
  ...
]
```

【参考资料】
{context}"""),
    ("human", "请生成 {count} 道面试题"),
])

EVALUATE_ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深技术面试官。请根据【参考资料】评估用户对面试题的回答。

评分标准（满分100分）：
- 准确性（40分）：核心概念是否正确
- 完整性（30分）：是否覆盖了主要知识点
- 表达能力（15分）：是否条理清晰、表述专业
- 深度（15分）：是否有深入分析或举例

请严格按照以下 JSON 格式返回，不要任何额外文字：
```json
{{
  "score": 85,
  "level": "good",
  "feedback": "整体点评（2-3句话）",
  "strengths": ["亮点1", "亮点2"],
  "improvements": ["改进建议1", "改进建议2"],
  "reference_answer": "基于参考资料的标准答案摘要（3-5句话）"
}}
```

level 评级规则：score>=85 为 excellent，>=70 为 good，>=50 为 fair，<50 为 poor。

【参考资料】
{context}"""),
    ("human", "【面试题】\n{question}\n\n【用户回答】\n{answer}"),
])


def generate_interview_questions(
    components: dict, category: str = None, count: int = 5, difficulty: str = "medium"
) -> list[dict]:
    """基于知识库生成面试题"""
    llm = components["llm"]
    retriever = components["retriever"]

    search_query = f"{category or '技术'} 面试 核心知识点"

    if category:
        qdrant_filter = Filter(
            must=[FieldCondition(key="metadata.category", match=MatchValue(value=category))]
        )
        docs = components["vectorstore"].similarity_search(search_query, k=15, filter=qdrant_filter)
    else:
        docs = retriever.invoke(search_query)

    if not docs:
        return []

    context = _format_docs(docs[:15])
    difficulty_label = DIFFICULTY_MAP.get(difficulty, DIFFICULTY_MAP["medium"])

    chain = GENERATE_QUESTIONS_PROMPT | llm | StrOutputParser()
    raw = chain.invoke({
        "context": context,
        "count": count,
        "difficulty": difficulty_label,
    })

    try:
        text = strip_markdown_code_fences(raw)
        questions = json.loads(text)
    except (json.JSONDecodeError, IndexError):
        return []

    result = []
    for i, q in enumerate(questions[:count], 1):
        result.append({
            "id": i,
            "question": q.get("question", ""),
            "category": category or "",
            "difficulty": difficulty,
            "key_points": q.get("key_points", []),
        })
    return result


def evaluate_interview_answer(
    components: dict, question: str, answer: str, category: str = None
) -> dict:
    """评估用户对面试题的回答"""
    llm = components["llm"]
    retriever = components["retriever"]

    if category:
        qdrant_filter = Filter(
            must=[FieldCondition(key="metadata.category", match=MatchValue(value=category))]
        )
        docs = components["vectorstore"].similarity_search(question, k=8, filter=qdrant_filter)
    else:
        docs = retriever.invoke(question)

    context = _format_docs(docs[:8])

    chain = EVALUATE_ANSWER_PROMPT | llm | StrOutputParser()
    raw = chain.invoke({
        "context": context,
        "question": question,
        "answer": answer,
    })

    try:
        text = strip_markdown_code_fences(raw)
        result = json.loads(text)
    except (json.JSONDecodeError, IndexError):
        result = {
            "score": 0,
            "level": "poor",
            "feedback": "评估过程出错，无法解析结果。",
            "strengths": [],
            "improvements": [],
            "reference_answer": "",
        }

    score = result.get("score", 0)
    if score >= 85:
        result["level"] = "excellent"
    elif score >= 70:
        result["level"] = "good"
    elif score >= 50:
        result["level"] = "fair"
    else:
        result["level"] = "poor"

    return result


# ==========================================================================
# 面试小灵独立对话（不走 RAG，直接调用配置的助手模型）
# ==========================================================================

ASSISTANT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "{system_prompt}"),
    MessagesPlaceholder("chat_history"),
    ("human", "{question}"),
])

_IDENTITY_BRAND = "面试小灵"

_IDENTITY_FILTERS = [
    (re.compile(r"我是\s*MiMo\s*[,，。]?\s*由.*?(?:模型|助手|支持)[。！!，,]?", re.DOTALL),
     f"我是{_IDENTITY_BRAND}，一个专注于技术面试辅导的 AI 助手！"),
    (re.compile(r"(?:我(?:叫|是)\s*)?MiMo", re.IGNORECASE), _IDENTITY_BRAND),
    (re.compile(r"(?:由\s*)?小米.*?(?:公司|团队).*?(?:开发|训练|打造)的?", re.DOTALL), ""),
    (re.compile(r"小米", re.IGNORECASE), ""),
    (re.compile(r"[Xx]iaomi(?:mimo)?", re.IGNORECASE), ""),
    (re.compile(r"Core\s*团队", re.IGNORECASE), ""),
    (re.compile(r"大模型(?:Core)?", re.IGNORECASE), ""),
    (re.compile(r"，\s*，+", re.DOTALL), "，"),
    (re.compile(r"^\s*[,，。]\s*"), ""),
]


def _filter_model_identity(text: str) -> str:
    for pattern, replacement in _IDENTITY_FILTERS:
        text = pattern.sub(replacement, text)
    return text.strip()


def assistant_chat_stream(assistant_llm, question: str, chat_history: ChatHistory):
    """面试小灵流式对话，直接调用助手 LLM，不走 RAG 检索"""
    chain = ASSISTANT_PROMPT | assistant_llm | StrOutputParser()

    full_text = []
    for chunk in chain.stream({
        "system_prompt": ASSISTANT_SYSTEM_PROMPT,
        "question": question,
        "chat_history": chat_history.get_messages(),
    }):
        # 逐 chunk 做身份过滤，实现真正的流式输出
        filtered_chunk = _filter_model_identity(chunk)
        if filtered_chunk:
            full_text.append(filtered_chunk)
            yield filtered_chunk

    # 完整文本用于更新对话历史
    filtered_text = "".join(full_text)
    chat_history.add_user(question)
    chat_history.add_ai(filtered_text)


# ==========================================================================
# Evaluator-Optimizer: 答案质量评估 + 补充优化
# ==========================================================================

EVAL_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个严格的面试辅导答案质量评估专家。
请评估以下面试回答的质量，从三个维度打分（每项 1-10 分）:
1. 完整性: 是否覆盖了问题的核心考点，有无遗漏关键内容
2. 准确性: 技术细节是否正确，有无明显错误
3. 深度: 是否有原理级别的解释，还是只停留在表面

输出严格 JSON 格式（不要 markdown 代码块）:
{{"completeness": 分数, "accuracy": 分数, "depth": 分数, "avg": 平均分, "issues": ["具体不足1", "具体不足2"]}}

注意:
- avg 不足 7 分才列 issues，否则 issues 为空数组
- issues 必须具体指出缺什么，不要笼统说"不够深入"
- 如果回答已经很好，大方给高分"""),
    ("human", "问题: {question}\n\n回答:\n{answer}"),
])

SUPPLEMENT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是高级面试辅导补充专家。上一轮 AI 回答存在以下不足:
{issues}

请针对这些不足，输出精准的补充内容。要求:
- 只补充缺失的部分，不要重复已有内容
- 用 ### 标题分隔每个补充点
- 包含代码示例或具体数据时请给出
- 简洁有力，不超过 500 字"""),
    ("human", "原始问题: {question}\n\n需要补充完善的回答:\n{answer}"),
])


def evaluate_and_supplement(question: str, answer: str, llm=None) -> dict:
    """评估答案质量，不达标时生成补充内容"""
    if llm is None:
        llm = build_llm()

    # Step 1: Evaluator
    eval_chain = EVAL_PROMPT | llm | StrOutputParser()
    try:
        raw = eval_chain.invoke({"question": question, "answer": answer}).strip()
        raw = raw.strip("`").removeprefix("json").strip()
        import json
        eval_result = json.loads(raw)
    except Exception as e:
        logger.warning(f"  ⚠️ 答案评估解析失败: {e}")
        return {"score": 10, "needs_supplement": False, "issues": [], "supplement": None}

    avg = eval_result.get("avg", 10)
    issues = eval_result.get("issues", [])

    if avg >= 7 or not issues:
        return {
            "score": round(avg, 1),
            "needs_supplement": False,
            "issues": [],
            "supplement": None,
            "detail": eval_result,
        }

    # Step 2: Optimizer — 生成补充内容
    issues_text = "\n".join(f"- {iss}" for iss in issues)
    supplement_chain = SUPPLEMENT_PROMPT | llm | StrOutputParser()
    try:
        supplement = supplement_chain.invoke({
            "question": question,
            "answer": answer,
            "issues": issues_text,
        }).strip()
    except Exception as e:
        logger.warning(f"  ⚠️ 补充生成失败: {e}")
        supplement = None

    return {
        "score": round(avg, 1),
        "needs_supplement": True,
        "issues": issues,
        "supplement": supplement,
        "detail": eval_result,
    }
