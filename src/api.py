"""
api.py — FastAPI REST API
提供面试知识问答的 HTTP 接口，支持流式/非流式输出、多会话管理

启动方式:
  python -m uvicorn src.api:app --reload --host 0.0.0.0 --port 8000
"""

import asyncio
import json
import os
import sys
import time
import logging
from src.logger import setup_logging

logger = logging.getLogger(__name__)
from contextlib import asynccontextmanager

# 避免 Windows GBK 控制台遇到 emoji 时直接崩溃
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from fastapi import FastAPI, HTTPException, Header, Depends, Request, File, Form, UploadFile, BackgroundTasks
from fastapi.responses import StreamingResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from src.schemas import (
    AskRequest, AskResponse, SourceDetail,
    IngestRequest, IngestResponse,
    CrawlRequest, CrawlResponse,
    SessionResponse, ClearSessionResponse,
    HealthResponse,
    CategoriesResponse,
    InterviewGenerateRequest, InterviewGenerateResponse, InterviewQuestion,
    InterviewEvaluateRequest, InterviewEvaluateResponse,
    KnowledgeSummaryRequest, KnowledgeSummaryResponse,
)
from src.chain import (
    build_chain, ask, ask_stream, ChatHistory,
    generate_interview_questions, evaluate_interview_answer,
    generate_knowledge_summary,
    build_assistant_llm, assistant_chat_stream,
    algorithm_ask, algorithm_ask_stream,
    interview_qa_ask, interview_qa_ask_stream,
)
from src.session_store import SessionStore
from src.vectorstore import get_qdrant_client
from config import (
    API_KEY_REQUIRED,
    API_KEYS,
    RATE_LIMIT_ENABLED,
    RATE_LIMIT_REQUESTS,
    RATE_LIMIT_WINDOW,
    SESSION_STORE_PATH,
    SESSION_MAX_ROUNDS,
    QUERY_REWRITE_ENABLED,
    HYBRID_SEARCH_ENABLED,
    QDRANT_COLLECTION_NAME,
    RERANKER_PROVIDER,
    AUTO_SYNC_ENABLED,
)
from src.progress_tracker import load_progress, reset_progress, track_qa, track_interview
from src.utils import SUPPORTED_EXTENSIONS



# ===== 全局状态 =====
components: dict = {}
components_lock = asyncio.Lock()
assistant_llm = None
session_store: SessionStore | None = None
rate_limits: dict[str, dict[str, float]] = {}


def _get_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> str:
    """获取并校验 API Key，支持 X-API-Key / Authorization: Bearer"""
    api_key = x_api_key
    if not api_key and authorization:
        if authorization.startswith("Bearer "):
            api_key = authorization[len("Bearer "):].strip()

    if API_KEY_REQUIRED:
        if not api_key or api_key not in API_KEYS:
            raise HTTPException(status_code=401, detail="未授权：无效或缺失 API Key")
        return api_key

    return api_key or "anonymous"


def _check_rate_limit(api_key: str = Depends(_get_api_key)) -> None:
    """简单限流：固定窗口计数"""
    if not RATE_LIMIT_ENABLED:
        return

    now = time.time()

    # 清理过期的限流记录（避免内存泄漏）
    expired_keys = [k for k, v in rate_limits.items() if now - v["window_start"] > RATE_LIMIT_WINDOW * 2]
    for k in expired_keys:
        del rate_limits[k]

    record = rate_limits.get(api_key, {"window_start": now, "count": 0})
    window_start = record["window_start"]
    if now - window_start >= RATE_LIMIT_WINDOW:
        record = {"window_start": now, "count": 0}

    record["count"] += 1
    if record["count"] > RATE_LIMIT_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail=f"请求过于频繁，请在 {RATE_LIMIT_WINDOW} 秒后重试。",
        )

    rate_limits[api_key] = record


def _get_session(session_id: str) -> ChatHistory:
    """获取或创建会话历史"""
    if session_store is None:
        raise RuntimeError("SessionStore 未初始化")
    return session_store.get(session_id)


# ===== 生命周期 =====
@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时加载 RAG 组件与会话存储"""
    setup_logging()
    global components, session_store, assistant_llm
    session_store = SessionStore(SESSION_STORE_PATH, max_rounds=SESSION_MAX_ROUNDS)

    logger.info("🚀 正在加载 RAG 问答系统...")
    try:
        components = build_chain()
        logger.info("✅ RAG 系统加载完成！API 已就绪。")
    except Exception as e:
        logger.error(f"⚠️  RAG 系统加载失败: {e}")
        logger.warning("💡 部分接口（/ask）将不可用，请先运行知识库构建")

    logger.info("🤖 正在加载面试小灵模型...")
    try:
        assistant_llm = build_assistant_llm()
        logger.info("✅ 面试小灵模型加载完成！")
    except Exception as e:
        logger.error(f"⚠️  面试小灵模型加载失败: {e}")
        logger.warning("💡 面试小灵将不可用，请检查 .env 中的 ASSISTANT_* 或 LLM_* 配置")

    # 启动后台自动同步调度器
    from src.sync_scheduler import start_sync_scheduler, stop_sync_scheduler
    start_sync_scheduler()

    yield

    # 停止后台自动同步调度器
    stop_sync_scheduler()

    if session_store is not None:
        session_store.save()
    logger.info("👋 API 服务关闭")


# ===== FastAPI 实例 =====
BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(
    title="面试知识问答 Agent API",
    description="基于 Advanced RAG（Reranker + 混合检索 + 多轮对话）的面试知识问答接口",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

# 允许跨域（前端对接用）
# 注意：allow_origins=["*"] 与 allow_credentials=True 不能同时使用（CORS 规范限制）
# 生产环境应配置具体的允许域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===== 问答接口 =====

@app.post("/api/ask", response_model=AskResponse, summary="提问面试题")
async def api_ask(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    非流式问答接口
    
    - 支持多轮对话（通过 session_id 区分会话）
    - 自动查询改写 + 混合检索 + Reranker 精排
    """
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    # 为该会话获取对话历史（通过参数传递，避免线程安全问题）
    session_history = _get_session(req.session_id)

    try:
        result = await asyncio.to_thread(ask, components, req.question, category=req.category, answer_style=req.answer_style, sources_only=req.sources_only, chat_history=session_history)
        if session_store is not None:
            session_store.save()

        meta = result.get("meta", {})

        # 记录学习进度统计
        try:
            actual_category = req.category or meta.get("auto_category")
            track_qa(actual_category)
        except Exception as pe:
            logger.warning(f"⚠️ 记录 Q&A 进度失败: {pe}")

        return AskResponse(
            answer=result["answer"],
            sources=[SourceDetail(**s) if isinstance(s, dict) else SourceDetail(source=s) for s in result.get("sources", [])],
            rewritten_query=result.get("rewritten_query"),
            chat_rounds=len(session_history),
            confidence=meta.get("confidence", 1.0),
            confidence_label=meta.get("confidence_label", "high"),
            confidence_warning=meta.get("confidence_warning"),
            context=result.get("context", ""),
            auto_category=meta.get("auto_category"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"问答失败: {str(e)}")


@app.post("/api/ask/stream", summary="流式提问面试题")
async def api_ask_stream(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    流式问答接口（SSE）
    
    返回 text/event-stream，前端可通过 EventSource 或 fetch 读取
    """
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    # 通过参数传递对话历史，避免线程安全问题
    session_history = _get_session(req.session_id)

    actual_question = req.question
    if req.file_context:
        file_label = req.file_name or "上传文件"
        actual_question = f"{req.question}\n\n---\n【附件: {file_label}】内容如下:\n{req.file_context}"

    async def generate():
        try:
            loop = asyncio.get_running_loop()
            queue = asyncio.Queue()

            def worker():
                try:
                    for item in ask_stream(
                        components,
                        actual_question,
                        category=req.category,
                        answer_style=req.answer_style,
                        sources_only=req.sources_only,
                        chat_history=session_history,
                    ):
                        if isinstance(item, dict) and "__metadata__" in item:
                            loop.call_soon_threadsafe(queue.put_nowait, ("metadata", item["__metadata__"]))
                        else:
                            loop.call_soon_threadsafe(queue.put_nowait, ("chunk", item))
                    loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
                except Exception as e:
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", e))

            # 在后台线程运行同步生成器
            asyncio.create_task(asyncio.to_thread(worker))

            meta = {}
            # 从队列中异步读取 chunk 并立即流式 yield 发送
            while True:
                status, val = await queue.get()
                if status == "done":
                    break
                elif status == "error":
                    raise val
                elif status == "metadata":
                    meta = val
                elif status == "chunk":
                    yield f"data: {json.dumps({'token': val}, ensure_ascii=False)}\n\n"

            if session_store is not None:
                session_store.save()

            # 记录学习进度统计 (包含自动分类)
            try:
                actual_category = req.category or meta.get("auto_category")
                track_qa(actual_category)
            except Exception as pe:
                logger.warning(f"⚠️ 记录 Q&A 进度失败: {pe}")

            yield f"event: metadata\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: [DONE]\n\n"

        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


# ===== 算法刷题专用接口 =====

@app.post("/api/algorithm/ask", response_model=AskResponse, summary="算法刷题问答")
async def api_algorithm_ask(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    算法刷题专用非流式问答接口

    - 自动过滤到「7. 算法题库」分类
    - 使用算法专用提示词，强调代码实现和复杂度分析
    - 支持多轮对话（通过 session_id 区分会话）
    """
    if not (req.session_id.startswith("algo-") or req.session_id == "default-algo"):
        raise HTTPException(
            status_code=400,
            detail="无效的会话ID：算法刷题模式下，会话ID必须以 'algo-' 开头或为 'default-algo'"
        )

    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    session_history = _get_session(req.session_id)

    try:
        result = await asyncio.to_thread(algorithm_ask, components, req.question, answer_style=req.answer_style, chat_history=session_history, code=req.code)
        if session_store is not None:
            session_store.save()

        meta = result.get("meta", {})

        # 记录学习进度统计
        try:
            track_qa("7. 算法题库")
        except Exception as pe:
            logger.warning(f"⚠️ 记录算法进度失败: {pe}")

        return AskResponse(
            answer=result["answer"],
            sources=[SourceDetail(**s) if isinstance(s, dict) else SourceDetail(source=s) for s in result.get("sources", [])],
            rewritten_query=result.get("rewritten_query"),
            chat_rounds=len(session_history),
            confidence=meta.get("confidence", 1.0),
            confidence_label=meta.get("confidence_label", "high"),
            confidence_warning=meta.get("confidence_warning"),
            context=result.get("context", ""),
            auto_category="7. 算法题库",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"算法问答失败: {str(e)}")


@app.post("/api/algorithm/ask/stream", summary="算法刷题流式问答")
async def api_algorithm_ask_stream(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    算法刷题专用流式问答接口（SSE）

    - 自动过滤到「7. 算法题库」分类
    - 使用算法专用提示词
    - 返回 text/event-stream
    """
    if not (req.session_id.startswith("algo-") or req.session_id == "default-algo"):
        raise HTTPException(
            status_code=400,
            detail="无效的会话ID：算法刷题模式下，会话ID必须以 'algo-' 开头或为 'default-algo'"
        )

    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    session_history = _get_session(req.session_id)

    actual_question_algo = req.question
    if req.file_context:
        file_label = req.file_name or "上传文件"
        actual_question_algo = f"{req.question}\n\n---\n【附件: {file_label}】内容如下:\n{req.file_context}"

    async def generate():
        try:
            loop = asyncio.get_running_loop()
            queue = asyncio.Queue()

            def worker():
                try:
                    for item in algorithm_ask_stream(
                        components,
                        actual_question_algo,
                        answer_style=req.answer_style,
                        chat_history=session_history,
                        code=req.code,
                    ):
                        if isinstance(item, dict) and "__metadata__" in item:
                            loop.call_soon_threadsafe(queue.put_nowait, ("metadata", item["__metadata__"]))
                        else:
                            loop.call_soon_threadsafe(queue.put_nowait, ("chunk", item))
                    loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
                except Exception as e:
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", e))

            asyncio.create_task(asyncio.to_thread(worker))

            meta = {}
            while True:
                status, val = await queue.get()
                if status == "done":
                    break
                elif status == "error":
                    raise val
                elif status == "metadata":
                    meta = val
                elif status == "chunk":
                    yield f"data: {json.dumps({'token': val}, ensure_ascii=False)}\n\n"

            if session_store is not None:
                session_store.save()

            try:
                track_qa("7. 算法题库")
            except Exception as pe:
                logger.warning(f"⚠️ 记录算法进度失败: {pe}")

            yield f"event: metadata\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: [DONE]\n\n"

        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


# ===== 面试问答专用接口（排除算法题库） =====

@app.post("/api/interview-qa/ask", response_model=AskResponse, summary="面试知识问答")
async def api_interview_qa_ask(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    面试问答专用非流式接口

    - 排除算法题库分类，专注于面试知识问答
    - 使用面试问答专用提示词
    - 支持多轮对话（通过 session_id 区分会话）
    """
    if not (req.session_id.startswith("rag-") or req.session_id == "default-rag" or req.session_id == "default"):
        raise HTTPException(
            status_code=400,
            detail="无效的会话ID：面试问答模式下，会话ID必须以 'rag-' 开头或为 'default-rag'"
        )

    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    session_history = _get_session(req.session_id)

    try:
        result = await asyncio.to_thread(interview_qa_ask, components, req.question, answer_style=req.answer_style, chat_history=session_history)
        if session_store is not None:
            session_store.save()

        meta = result.get("meta", {})

        # 记录学习进度统计
        try:
            actual_category = meta.get("auto_category")
            track_qa(actual_category)
        except Exception as pe:
            logger.warning(f"⚠️ 记录面试进度失败: {pe}")

        return AskResponse(
            answer=result["answer"],
            sources=[SourceDetail(**s) if isinstance(s, dict) else SourceDetail(source=s) for s in result.get("sources", [])],
            rewritten_query=result.get("rewritten_query"),
            chat_rounds=len(session_history),
            confidence=meta.get("confidence", 1.0),
            confidence_label=meta.get("confidence_label", "high"),
            confidence_warning=meta.get("confidence_warning"),
            context=result.get("context", ""),
            auto_category=meta.get("auto_category"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"面试问答失败: {str(e)}")


@app.post("/api/interview-qa/ask/stream", summary="面试知识流式问答")
async def api_interview_qa_ask_stream(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    面试问答专用流式接口（SSE）

    - 排除算法题库分类
    - 使用面试问答专用提示词
    - 返回 text/event-stream
    """
    if not (req.session_id.startswith("rag-") or req.session_id == "default-rag" or req.session_id == "default"):
        raise HTTPException(
            status_code=400,
            detail="无效的会话ID：面试问答模式下，会话ID必须以 'rag-' 开头或为 'default-rag'"
        )

    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    session_history = _get_session(req.session_id)

    actual_question_iq = req.question
    if req.file_context:
        file_label = req.file_name or "上传文件"
        actual_question_iq = f"{req.question}\n\n---\n【附件: {file_label}】内容如下:\n{req.file_context}"

    async def generate():
        try:
            loop = asyncio.get_running_loop()
            queue = asyncio.Queue()

            def worker():
                try:
                    for item in interview_qa_ask_stream(
                        components,
                        actual_question_iq,
                        answer_style=req.answer_style,
                        chat_history=session_history,
                    ):
                        if isinstance(item, dict) and "__metadata__" in item:
                            loop.call_soon_threadsafe(queue.put_nowait, ("metadata", item["__metadata__"]))
                        else:
                            loop.call_soon_threadsafe(queue.put_nowait, ("chunk", item))
                    loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
                except Exception as e:
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", e))

            asyncio.create_task(asyncio.to_thread(worker))

            meta = {}
            while True:
                status, val = await queue.get()
                if status == "done":
                    break
                elif status == "error":
                    raise val
                elif status == "metadata":
                    meta = val
                elif status == "chunk":
                    yield f"data: {json.dumps({'token': val}, ensure_ascii=False)}\n\n"

            if session_store is not None:
                session_store.save()

            try:
                actual_category = meta.get("auto_category")
                track_qa(actual_category)
            except Exception as pe:
                logger.warning(f"⚠️ 记录面试进度失败: {pe}")

            yield f"event: metadata\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: [DONE]\n\n"

        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


# ===== 知识库管理 =====

@app.post("/api/ingest", response_model=IngestResponse, summary="构建知识库索引")
async def api_ingest(
    req: IngestRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """将 data/raw/ 下的文档向量化并存入 Qdrant（支持增量/全量）"""
    try:
        global components
        async with components_lock:
            # 在运行构建前，释放已有客户端对本地文件数据库的占用锁
            if components and "vectorstore" in components:
                try:
                    components["vectorstore"].client.close()
                except Exception:
                    pass
                components.clear()

        from src.ingest import run_ingest
        await asyncio.to_thread(run_ingest, rebuild=req.rebuild)

        # 重新加载组件
        async with components_lock:
            components = build_chain()

        return IngestResponse(
            status="success",
            message="知识库索引构建完成",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"构建失败: {str(e)}")


@app.post("/api/crawl", response_model=CrawlResponse, summary="爬取知识库")
async def api_crawl(
    req: CrawlRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """从 GitHub 爬取面试题 Markdown 文档"""
    try:
        from src.crawler import crawl_github_sources
        await asyncio.to_thread(crawl_github_sources)
        return CrawlResponse(status="success", message="爬取完成")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"爬取失败: {str(e)}")


def verify_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    """验证 GitHub Webhook 签名 (HMAC-SHA256)"""
    import hmac
    import hashlib
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    
    expected_sig = signature_header.split("sha256=")[-1].strip()
    mac = hmac.new(secret.encode("utf-8"), msg=payload_body, digestmod=hashlib.sha256)
    computed_sig = mac.hexdigest()
    
    return hmac.compare_digest(computed_sig, expected_sig)


@app.post("/api/webhook/github", summary="GitHub Webhook 接收并自动触发增量更新")
async def api_github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    x_github_event: str | None = Header(default=None, alias="X-GitHub-Event"),
):
    """
    GitHub Webhook 接收端点

    - 支持校验 HMAC-SHA256 签名，保障安全性 (通过 X-Hub-Signature-256 头)
    - 解析 Push Event payload，提取分支和变更文件信息
    - 校验成功后在后台启动爬虫和知识库增量入库
    """
    from config import GITHUB_WEBHOOK_SECRET

    body = await request.body()

    if GITHUB_WEBHOOK_SECRET:
        if not x_hub_signature_256:
            raise HTTPException(status_code=401, detail="未授权：缺失 GitHub 签名标头 X-Hub-Signature-256")

        if not verify_signature(body, x_hub_signature_256, GITHUB_WEBHOOK_SECRET):
            raise HTTPException(status_code=401, detail="未授权：GitHub Webhook 签名校验失败")
    else:
        logger.warning("⚠️  警告: 未配置 GITHUB_WEBHOOK_SECRET，GitHub Webhook 签名校验已跳过！")

    # 只处理 push 事件（ping 事件直接返回成功用于 GitHub 连通性测试）
    if x_github_event == "ping":
        return {"status": "success", "message": "pong"}

    # 解析 Push Event payload
    webhook_details = {"event": x_github_event or "unknown"}
    try:
        payload = json.loads(body)
        ref = payload.get("ref", "")
        webhook_details["ref"] = ref
        webhook_details["repository"] = payload.get("repository", {}).get("full_name", "")

        commits = payload.get("commits", [])
        changed_files = set()
        for commit in commits:
            changed_files.update(commit.get("added", []))
            changed_files.update(commit.get("modified", []))
            changed_files.update(commit.get("removed", []))
        webhook_details["commits_count"] = len(commits)
        webhook_details["changed_files_count"] = len(changed_files)

        # 只对 main/master 分支的推送触发同步
        branch = ref.split("/")[-1] if ref.startswith("refs/heads/") else ""
        if branch and branch not in ("main", "master"):
            return {
                "status": "skipped",
                "message": f"非主分支推送 ({branch})，跳过同步",
                "ref": ref,
            }

        # 没有文件变更的空推送也跳过
        if commits and not changed_files:
            return {
                "status": "skipped",
                "message": "推送中无文件变更，跳过同步",
            }
    except (json.JSONDecodeError, AttributeError):
        pass

    from src.sync_scheduler import run_sync_safely
    background_tasks.add_task(run_sync_safely, "GitHub Webhook", webhook_details)

    return {"status": "success", "message": "已成功接收 Webhook，自动同步任务已在后台启动", "details": webhook_details}



@app.get("/api/sync/status", summary="查询同步状态与历史记录")
async def api_sync_status(
    api_key: str = Depends(_get_api_key),
):
    """获取当前同步任务状态、最近同步记录和调度器配置"""
    from src.sync_scheduler import get_sync_status
    return get_sync_status()


@app.post("/api/sync/trigger", summary="手动触发一次增量同步")
async def api_sync_trigger(
    background_tasks: BackgroundTasks,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """手动触发一次爬虫 + 增量入库同步（后台异步执行）"""
    from src.sync_scheduler import run_sync_safely
    background_tasks.add_task(run_sync_safely, "手动触发")
    return {"status": "success", "message": "手动同步任务已在后台启动"}


@app.get("/api/documents", summary="获取已入库文档列表")
async def api_list_documents(
    api_key: str = Depends(_get_api_key),
):
    """递归扫描 data/raw/ 下的文档，返回文件名、分类、大小、修改时间及入库状态"""
    try:
        from src.ingest import _load_ingest_log, RAW_DATA_DIR
        ingest_log = _load_ingest_log()
        docs_list = []

        if os.path.exists(RAW_DATA_DIR):
            for root, _, files in os.walk(RAW_DATA_DIR):
                for fname in files:
                    ext = os.path.splitext(fname)[1].lower()
                    if ext not in SUPPORTED_EXTENSIONS:
                        continue
                    filepath = os.path.join(root, fname)
                    file_key = os.path.relpath(filepath, RAW_DATA_DIR).replace("\\", "/")
                    
                    parent = os.path.relpath(root, RAW_DATA_DIR)
                    if parent == "." or not parent:
                        category = "其他"
                    else:
                        category = parent.replace("\\", "/").split("/")[0]
                        
                    stat = os.stat(filepath)
                    import datetime
                    mtime = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                    
                    docs_list.append({
                        "source": file_key,
                        "filename": fname,
                        "category": category,
                        "size_bytes": stat.st_size,
                        "last_modified": mtime,
                        "status": "ingested" if file_key in ingest_log else "pending"
                    })
        return {"documents": docs_list, "total": len(docs_list)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档列表失败: {str(e)}")


@app.post("/api/upload", summary="上传单个文档并直接写入向量库")
async def api_upload_document(
    file: UploadFile = File(...),
    category: str = Form("其他"),
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """上传文档，保存到磁盘，并自动加载、分块、去重并增量导入向量库"""
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {ext}。支持的格式包括: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
        
    category = category.strip() or "其他"
    from src.ingest import RAW_DATA_DIR, _file_hash, _load_ingest_log, _save_ingest_log, get_embeddings, load_vectorstore, build_vectorstore, split_documents
    from config import QDRANT_COLLECTION_NAME
    from src.doc_loader import load_file
    from src.dedup import deduplicate_chunks
    from src.vectorstore import delete_by_source, get_qdrant_client
    
    save_dir = os.path.join(RAW_DATA_DIR, category)
    os.makedirs(save_dir, exist_ok=True)
    filepath = os.path.join(save_dir, file.filename)
    
    try:
        contents = await file.read()
        with open(filepath, "wb") as f:
            f.write(contents)
            
        file_key = os.path.relpath(filepath, RAW_DATA_DIR).replace("\\", "/")
        current_hash = _file_hash(filepath)
        
        docs = load_file(filepath, category)
        if not docs:
            if os.path.exists(filepath):
                os.remove(filepath)
            raise HTTPException(status_code=400, detail="文档内容为空或解析失败")
            
        chunks = split_documents(docs)
        if not chunks:
            raise HTTPException(status_code=400, detail="分块失败，文档过短或无可分割文本")
            
        chunks = deduplicate_chunks(chunks)
        
        client = get_qdrant_client()
        try:
            delete_by_source(file_key, client=client)
            exists = client.collection_exists(QDRANT_COLLECTION_NAME)
        finally:
            client.close()
            
        embeddings = get_embeddings()
        if exists:
            vectorstore = load_vectorstore(embeddings)
            vectorstore.add_documents(chunks)
            vectorstore.client.close()
        else:
            vectorstore = build_vectorstore(chunks, embeddings)
            vectorstore.client.close()
            
        ingest_log = _load_ingest_log()
        ingest_log[file_key] = current_hash
        _save_ingest_log(ingest_log)
        
        global components
        try:
            async with components_lock:
                if components and "vectorstore" in components:
                    try:
                        components["vectorstore"].client.close()
                    except Exception:
                        pass
                    components.clear()
                components = build_chain()
            logger.info("🔥 RAG components 实时热重载完成！")
        except Exception as e:
            logger.error(f"⚠️ 热重载链失败: {e}")

        return {
            "status": "success",
            "filename": file.filename,
            "category": category,
            "source": file_key,
            "chunks_count": len(chunks)
        }
    except HTTPException:
        raise
    except Exception as e:
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=f"上传入库失败: {str(e)}")


@app.delete("/api/documents/{source:path}", summary="删除文档物理文件及向量")
async def api_delete_document(
    source: str,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """根据相对路径（如 category/filename）删除物理文件并物理清除 Qdrant 里的对应向量"""
    from src.ingest import RAW_DATA_DIR, _load_ingest_log, _save_ingest_log
    from src.vectorstore import delete_by_source
    
    source = source.replace("\\", "/")
    filepath = os.path.join(RAW_DATA_DIR, source)
    
    raw_abs = os.path.abspath(RAW_DATA_DIR)
    file_abs = os.path.abspath(filepath)
    if not file_abs.startswith(raw_abs):
        raise HTTPException(status_code=400, detail="非法的文档路径（禁止目录穿越）")
        
    deleted_file = False
    deleted_vector = False
    
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            deleted_file = True
            
            parent_dir = os.path.dirname(filepath)
            if parent_dir != os.path.normpath(RAW_DATA_DIR) and os.path.isdir(parent_dir):
                if not os.listdir(parent_dir):
                    os.rmdir(parent_dir)
                    logger.info(f"🧹 清理空分类目录: {parent_dir}")
        
        delete_by_source(source)
        deleted_vector = True
        
        ingest_log = _load_ingest_log()
        if source in ingest_log:
            del ingest_log[source]
            _save_ingest_log(ingest_log)
            
        global components
        try:
            async with components_lock:
                if components and "vectorstore" in components:
                    try:
                        components["vectorstore"].client.close()
                    except Exception:
                        pass
                    components.clear()
                components = build_chain()
            logger.info("🔥 RAG components 实时热重载完成！")
        except Exception as e:
            logger.error(f"⚠️ 热重载链失败: {e}")

        return {
            "status": "success",
            "source": source,
            "deleted_file": deleted_file,
            "deleted_vector": deleted_vector,
            "message": "文档及相关向量删除成功"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除文档失败: {str(e)}")


# ===== 文件解析（聊天附件） =====

PARSE_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".pptx", ".html"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

@app.post("/api/parse-file", summary="解析上传文件/图片，提取文本内容用于聊天")
async def api_parse_file(
    file: UploadFile = File(...),
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """解析文件提取文本，不写入知识库，仅用于当次聊天上下文"""
    import base64, tempfile
    ext = os.path.splitext(file.filename)[1].lower()

    contents = await file.read()

    if ext in IMAGE_EXTENSIONS:
        b64 = base64.b64encode(contents).decode("utf-8")
        mime = file.content_type or "image/png"
        data_url = f"data:{mime};base64,{b64}"

        # 用 VL 大模型理解图片内容
        ocr_text = None
        try:
            from openai import OpenAI
            from config import VL_API_KEY, VL_BASE_URL, VL_MODEL
            if VL_API_KEY:
                vl_client = OpenAI(api_key=VL_API_KEY, base_url=VL_BASE_URL)
                resp = vl_client.chat.completions.create(
                    model=VL_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": data_url}},
                            {"type": "text", "text": "请详细提取并描述这张图片中的所有文字内容、代码、公式、表格和关键信息。如果是代码截图，请完整还原代码。如果是架构图或流程图，请描述其结构和关系。直接输出内容，不要加前缀说明。"},
                        ],
                    }],
                    max_tokens=2000,
                )
                ocr_text = resp.choices[0].message.content.strip()
                logger.info(f"  🤖 VL 大模型识别完成，提取 {len(ocr_text)} 字符")
            else:
                logger.warning("  ⚠️ VL_API_KEY 未配置，跳过图片识别")
        except Exception as e:
            logger.warning(f"  ⚠️ VL 大模型识别失败: {e}")

        return {
            "type": "image",
            "filename": file.filename,
            "data_url": data_url,
            "text": ocr_text,
            "size": len(contents),
        }

    if ext not in PARSE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {ext}。支持: {', '.join(sorted(PARSE_EXTENSIONS | IMAGE_EXTENSIONS))}"
        )

    from src.doc_loader import load_file
    tmp = None
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
        tmp.write(contents)
        tmp.close()

        docs = load_file(tmp.name, "临时解析")
        text = "\n\n".join(d.page_content for d in docs if d.page_content.strip())
        if not text.strip():
            raise HTTPException(status_code=400, detail="文件内容为空或解析失败")

        MAX_CHARS = 8000
        truncated = len(text) > MAX_CHARS
        if truncated:
            text = text[:MAX_CHARS]

        return {
            "type": "document",
            "filename": file.filename,
            "data_url": None,
            "text": text,
            "size": len(contents),
            "truncated": truncated,
        }
    finally:
        if tmp and os.path.exists(tmp.name):
            os.unlink(tmp.name)


# ===== Evaluator-Optimizer 答案补充 =====

@app.post("/api/eval-supplement", summary="评估答案质量，不达标时生成补充")
async def api_eval_supplement(
    req: dict,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """后台异步评估答案，若不达标则生成补充优化内容"""
    question = req.get("question", "")
    answer = req.get("answer", "")
    if not question or not answer:
        raise HTTPException(status_code=400, detail="question 和 answer 不能为空")

    from src.chain import evaluate_and_supplement, build_llm
    llm = components.get("llm") if components else build_llm()

    result = await asyncio.to_thread(evaluate_and_supplement, question, answer, llm)
    return result


# ===== 知识库分类 =====

@app.get("/api/categories", response_model=CategoriesResponse, summary="获取知识库分类列表")
async def api_categories(
    api_key: str = Depends(_get_api_key),
):
    """获取知识库中所有可用的知识分类标签，用于前端分类筛选"""
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")
    from src.chain import get_categories
    cats = get_categories(components["vectorstore"])
    return CategoriesResponse(categories=cats, total=len(cats))


# ===== 会话管理 =====

@app.get("/api/sessions/{session_id}", response_model=SessionResponse, summary="查看会话历史")
async def api_get_session(
    session_id: str,
    api_key: str = Depends(_get_api_key),
):
    """获取指定会话的对话历史"""
    history = _get_session(session_id)
    messages = [
        {"role": "user" if msg.type == "human" else "assistant", "content": msg.content}
        for msg in history.get_messages()
    ]
    return SessionResponse(
        session_id=session_id,
        chat_rounds=len(history),
        messages=messages,
    )


@app.delete("/api/sessions/{session_id}", response_model=ClearSessionResponse, summary="清除会话")
async def api_clear_session(
    session_id: str,
    api_key: str = Depends(_get_api_key),
):
    """清除指定会话的对话历史"""
    if session_store is not None:
        session_store.clear(session_id)
    return ClearSessionResponse(
        status="success",
        session_id=session_id,
        message="对话历史已清除",
    )


@app.get("/api/sessions/{session_id}/export", summary="导出指定会话为 Markdown")
async def api_export_session(
    session_id: str,
    api_key: str = Depends(_get_api_key),
):
    """导出指定会话的对话历史为 Markdown 格式并触发下载"""
    history = _get_session(session_id)
    if not history or len(history) == 0:
        raise HTTPException(status_code=404, detail="会话不存在或暂无对话历史")
        
    import datetime
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    md_content = []
    md_content.append(f"# 面试问答会话备份 ({session_id})")
    md_content.append(f"- **导出时间**: {now_str}")
    md_content.append(f"- **对话轮数**: {len(history) // 2} 轮")
    md_content.append("\n---\n")
    
    messages = history.get_messages()
    for i, msg in enumerate(messages):
        if msg.type == "human":
            md_content.append(f"## 👤 提问 ({i//2 + 1})\n")
            md_content.append(msg.content)
            md_content.append("\n")
        else:
            md_content.append(f"### 🤖 回答 ({i//2 + 1})\n")
            md_content.append(msg.content)
            md_content.append("\n---\n")
            
    final_md = "\n".join(md_content)
    
    from io import BytesIO
    stream = BytesIO(final_md.encode("utf-8"))
    
    return StreamingResponse(
        stream,
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="session_export_{session_id}.md"',
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )


@app.get("/api/sessions", summary="列出所有会话")
async def api_list_sessions(
    api_key: str = Depends(_get_api_key),
):
    """列出所有活跃会话"""
    if session_store is None:
        return {"sessions": []}
    return {
        "sessions": [
            {"session_id": sid, "chat_rounds": len(session_store.get(sid))}
            for sid in session_store.list_sessions()
        ]
    }


# ===== 模拟面试 =====

@app.post("/api/interview/generate", response_model=InterviewGenerateResponse, summary="生成面试题")
async def api_interview_generate(
    req: InterviewGenerateRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """根据知识库分类和难度生成面试题"""
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    try:
        questions = await asyncio.to_thread(
            generate_interview_questions,
            components,
            category=req.category,
            count=req.count,
            difficulty=req.difficulty,
        )
        return InterviewGenerateResponse(
            questions=[InterviewQuestion(**q) for q in questions],
            total=len(questions),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"题目生成失败: {str(e)}")


@app.post("/api/interview/evaluate", response_model=InterviewEvaluateResponse, summary="评估面试回答")
async def api_interview_evaluate(
    req: InterviewEvaluateRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """评估用户对面试题的回答，给出评分和点评"""
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    try:
        result = await asyncio.to_thread(
            evaluate_interview_answer,
            components,
            question=req.question,
            answer=req.answer,
            category=req.category,
        )
        
        # 记录面试进度与薄弱点提取
        try:
            track_interview(result.get("score", 0), result.get("improvements", []), req.category)
        except Exception as pe:
            logger.warning(f"⚠️ 记录面试评估进度失败: {pe}")

        return InterviewEvaluateResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"评估失败: {str(e)}")


@app.post("/api/knowledge/summary", response_model=KnowledgeSummaryResponse, summary="核心考点归纳与学习建议")
async def api_knowledge_summary(
    req: KnowledgeSummaryRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """异步对问答内容进行核心考点与学习建议的总结归纳"""
    if not components:
        raise HTTPException(status_code=503, detail="RAG 系统未就绪，请先构建知识库")

    try:
        result = await asyncio.to_thread(
            generate_knowledge_summary,
            components,
            question=req.question,
            category=req.category,
        )
        return KnowledgeSummaryResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"考点归纳生成失败: {str(e)}")


def _get_last_sync_info() -> dict | None:
    try:
        from src.sync_scheduler import get_sync_status
        status = get_sync_status()
        return status.get("last_sync")
    except Exception:
        return None


# ===== 面试小灵接口 =====

@app.post("/api/assistant/chat", summary="面试小灵流式对话")
async def api_assistant_chat(
    req: AskRequest,
    api_key: str = Depends(_get_api_key),
    _: None = Depends(_check_rate_limit),
):
    """
    面试小灵流式对话接口（SSE）

    使用独立配置的助手模型直接对话，不走 RAG 检索管线。
    支持多轮对话（通过 session_id 区分会话）。
    """
    if assistant_llm is None:
        raise HTTPException(status_code=503, detail="面试小灵模型未就绪，请检查 .env 配置")

    session_history = _get_session(req.session_id)

    async def generate():
        try:
            loop = asyncio.get_running_loop()
            queue = asyncio.Queue()

            def worker():
                try:
                    for chunk in assistant_chat_stream(
                        assistant_llm,
                        req.question,
                        session_history,
                    ):
                        loop.call_soon_threadsafe(queue.put_nowait, ("chunk", chunk))
                    loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
                except Exception as e:
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", e))

            asyncio.create_task(asyncio.to_thread(worker))

            while True:
                status, val = await queue.get()
                if status == "done":
                    break
                elif status == "error":
                    raise val
                elif status == "chunk":
                    yield f"data: {json.dumps({'token': val}, ensure_ascii=False)}\n\n"

            if session_store is not None:
                session_store.save()

            yield "event: done\ndata: [DONE]\n\n"

        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


# ===== 健康检查 =====

@app.get("/api/health", response_model=HealthResponse, summary="健康检查")
async def api_health():
    """检查服务状态"""
    qdrant_ready = False
    index_count = 0
    collection_exists = False

    try:
        if components and "vectorstore" in components:
            client = components["vectorstore"].client
        else:
            client = get_qdrant_client()
        collection_exists = client.collection_exists(QDRANT_COLLECTION_NAME)
        qdrant_ready = True
        if collection_exists:
            index_count = client.count(collection_name=QDRANT_COLLECTION_NAME).count
    except Exception:
        qdrant_ready = False

    return HealthResponse(
        status="ok",
        version="1.0.0",
        knowledge_base_ready=bool(components),
        features={
            "reranker": RERANKER_PROVIDER != "none",
            "query_rewrite": QUERY_REWRITE_ENABLED,
            "hybrid_search": HYBRID_SEARCH_ENABLED,
            "multi_turn": True,
            "streaming": True,
            "api_key_required": API_KEY_REQUIRED,
            "rate_limit_enabled": RATE_LIMIT_ENABLED,
            "qdrant_ready": qdrant_ready,
            "qdrant_collection_exists": collection_exists,
            "qdrant_index_count": index_count,
            "session_persistence": session_store is not None,
            "session_count": session_store.session_count() if session_store is not None else 0,
            "auto_sync": AUTO_SYNC_ENABLED,
            "github_webhook": bool(os.getenv("GITHUB_WEBHOOK_SECRET")),
            "last_sync": _get_last_sync_info(),
        },
    )


# ===== 学习进度与可视化大屏 =====

@app.get("/api/progress", summary="获取学习进度与可视化报表数据")
async def api_get_progress(
    api_key: str = Depends(_get_api_key),
):
    """获取用户提问次数、模拟面试得分曲线、分类频次与薄弱考点标签云等进度报表数据"""
    try:
        data = load_progress()
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取学习进度失败: {str(e)}")


@app.post("/api/progress/reset", summary="重置学习进度")
async def api_reset_progress(
    api_key: str = Depends(_get_api_key),
):
    """清空所有历次学习进度打点数据与图表数据"""
    try:
        data = reset_progress()
        return {"status": "success", "message": "进度已成功重置", "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"重置学习进度失败: {str(e)}")


# ===== RAG 自动化评测监控 =====

EVAL_RUNNING = False
eval_lock = asyncio.Lock()

@app.get("/api/eval/history", summary="获取 RAG 评测指标历史数据")
async def api_get_eval_history(
    api_key: str = Depends(_get_api_key)
):
    """读取并返回 data/eval_history.json 的历史评测得分列表"""
    history_file = "data/eval_history.json"
    if not os.path.exists(history_file):
        return []
    try:
        with open(history_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取评测历史失败: {str(e)}")


@app.get("/api/eval/status", summary="查询评测运行状态")
async def api_get_eval_status(
    api_key: str = Depends(_get_api_key)
):
    """查询当前是否正在执行 RAG 自动化指标打分"""
    global EVAL_RUNNING
    return {"running": EVAL_RUNNING}


def _run_eval_background():
    global EVAL_RUNNING
    try:
        from eval import run_evaluation
        logger.info("⚖️ 后台异步启动 RAG 评测流水线 (LLM-as-a-judge)...")
        run_evaluation()
    except Exception as e:
        logger.error(f"❌ 后台评测失败: {e}")
    finally:
        EVAL_RUNNING = False
        logger.info("⚖️ 后台 RAG 评测运行完成并释放锁")


@app.post("/api/eval/run", summary="手动触发 RAG 自动化质量评测")
async def api_trigger_eval(
    background_tasks: BackgroundTasks,
    api_key: str = Depends(_get_api_key)
):
    """异步在后台启动 eval.py 指标跑测，防重复运行"""
    global EVAL_RUNNING
    if EVAL_RUNNING:
        return {"status": "warning", "message": "评测任务正在后台执行中，请勿重复触发"}
        
    async with eval_lock:
        if EVAL_RUNNING:
            return {"status": "warning", "message": "评测任务正在后台执行中，请勿重复触发"}
        EVAL_RUNNING = True
        background_tasks.add_task(_run_eval_background)
        
    return {"status": "success", "message": "已成功在后台启动评测任务，可轮询 /api/eval/status 获取状态"}

