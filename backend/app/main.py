"""FastAPI 主应用 - 支持SSE流式输出和RAG"""

import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import anyio
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.graph.workflow import run_multi_agent_chat, run_multi_agent_chat_stream, skill_registry
from app.user_system import init_db
from app.user_system import router as user_router

app = FastAPI(
    title="多智能体对话系统",
    description="基于 LangChain 和 LangGraph 的多智能体协作对话系统",
    version="1.0.0",
)

app.include_router(user_router)

logger = logging.getLogger("app")
if not logging.getLogger().handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def _json_log(event: str, **fields: Any) -> None:
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    try:
        logger.info(json.dumps(payload, ensure_ascii=False))
    except Exception:
        logger.info(str(payload))


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or request.headers.get("x-request-id")
        if not request_id:
            request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        started = time.perf_counter()
        response = None
        try:
            response = await call_next(request)
        except Exception as e:
            _json_log(
                "http.error",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                error=str(e),
            )
            raise
        finally:
            duration_ms = int((time.perf_counter() - started) * 1000)
            _json_log(
                "http.request",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status=getattr(response, "status_code", None),
                duration_ms=duration_ms,
            )

        if response is not None:
            response.headers["X-Request-Id"] = request_id
        return response


@app.on_event("startup")
def _startup():
    init_db()


# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestIdMiddleware)


class ChatMessage(BaseModel):
    """聊天消息模型"""

    role: str
    content: str
    agent: Optional[str] = None


class ChatRequest(BaseModel):
    """聊天请求模型"""

    message: str
    history: Optional[List[ChatMessage]] = None
    deep_thinking: bool = True
    use_rag: bool = True
    intent: str = ""
    collected_info: str = ""
    skip_guide: bool = False


class AgentResponse(BaseModel):
    """智能体响应"""

    agent: str
    content: str


class ChatResponse(BaseModel):
    """聊天响应模型"""

    responses: List[AgentResponse]
    final_response: str
    is_complex: bool
    extraction: Optional[Dict[str, Any]] = None
    extraction_html: Optional[str] = None


@app.get("/")
async def root():
    """根路由"""
    return {"message": "多智能体对话系统 API", "version": "1.0.0", "docs": "/docs"}


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "api_key_configured": bool(settings.OPENAI_API_KEY)}


class IntentRequest(BaseModel):
    """意图分析请求"""
    text: str


class IntentResponse(BaseModel):
    """意图分析响应"""
    intent: str


def _normalize_intent_label(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""

    lowered = re.sub(r"[\s\.\,\;\:\!\?\(\)\[\]\{\}\"'`]+", " ", text).strip().lower()
    lowered = lowered.splitlines()[0].strip()

    mapping = {
        "query": "查询",
        "查询": "查询",
        "command": "指令",
        "指令": "指令",
        "chat": "闲聊",
        "闲聊": "闲聊",
        "analysis": "分析",
        "分析": "分析",
        "creation": "创作",
        "创作": "创作",
    }

    for k, v in mapping.items():
        if lowered == k or lowered.startswith(k + " "):
            return v

    if "查询" in text or "query" in lowered:
        return "查询"
    if "指令" in text or "command" in lowered:
        return "指令"
    if "闲聊" in text or "chat" in lowered:
        return "闲聊"
    if "分析" in text or "analysis" in lowered:
        return "分析"
    if "创作" in text or "creation" in lowered:
        return "创作"

    if "未知" in text or "未识别" in text or "unknown" in lowered:
        return "未识别"

    return "未识别"


async def _detect_intent(text: str, request_id: str = "") -> str:
    """内部意图检测函数"""
    if not text.strip():
        return ""

    started = time.perf_counter()
    try:
        llm = ChatOpenAI(
            model=settings.MODEL_NAME,
            openai_api_key=settings.OPENAI_API_KEY,
            openai_api_base=settings.OPENAI_BASE_URL,
            temperature=0.0,
        )

        messages = [
            SystemMessage(
                content="""你是一个意图分类器。请将用户输入分类为以下类别之一：
- 查询 (Query): 寻求信息或知识
- 指令 (Command): 请求执行具体操作
- 闲聊 (Chat): 随意的交谈
- 分析 (Analysis): 请求数据分析或深度思考
- 创作 (Creation): 请求生成内容或代码

请只返回类别名称，不要包含其他内容。"""
            ),
            HumanMessage(content=text),
        ]

        response = await llm.ainvoke(messages)
        content = response.content.strip()
        # 移除 <think> 标签及其内容
        content = re.sub(r"<think>[\s\S]*?</think>", "", content).strip()
        normalized = _normalize_intent_label(content)
        _json_log(
            "intent.detect",
            request_id=request_id,
            input_chars=len(text),
            raw=content,
            intent=normalized,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        return normalized
    except Exception as e:
        _json_log(
            "intent.error",
            request_id=request_id,
            input_chars=len(text),
            error=str(e),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        return "未识别"


@app.post("/api/intent", response_model=IntentResponse)
async def analyze_intent(request: IntentRequest, http_request: Request):
    """分析用户输入的意图"""
    request_id = getattr(http_request.state, "request_id", "") or ""
    intent = await _detect_intent(request.text, request_id=request_id)
    return {"intent": intent, "request_id": request_id}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, http_request: Request):
    """处理聊天请求

    Args:
        request: 包含消息和历史记录的请求

    Returns:
        多智能体协作的响应结果
    """
    try:
        request_id = getattr(http_request.state, "request_id", "") or ""
        # 转换历史记录格式
        history = []
        if request.history:
            for msg in request.history:
                history.append({"role": msg.role, "content": msg.content})

        # 调用多智能体工作流
        result = await run_multi_agent_chat(
            user_query=request.message,
            history=history,
            deep_thinking=request.deep_thinking,
            use_rag=request.use_rag,
            intent=_normalize_intent_label(request.intent) if request.intent else "",
            request_id=request_id,
        )

        return ChatResponse(
            responses=result.get("responses", []),
            final_response=result.get("final_response", ""),
            is_complex=result.get("is_complex", False),
            extraction=result.get("extraction"),
            extraction_html=result.get("extraction_html"),
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/stream")
async def chat_stream(body: ChatRequest, request: Request):
    """SSE 流式聊天接口

    Args:
        body: 聊天请求参数
        request: FastAPI 请求对象
    """
    request_id = getattr(request.state, "request_id", "") or ""
    # 如果前端未传意图，后端自动补充检测
    intent = _normalize_intent_label(body.intent) if body.intent else ""
    if (not intent or intent == "未识别") and body.message:
        intent = await _detect_intent(body.message, request_id=request_id)

    async def event_generator():
        heartbeat_interval_s = float(os.getenv("SSE_HEARTBEAT_INTERVAL_S", "10"))
        idle_timeout_s = float(os.getenv("SSE_IDLE_TIMEOUT_S", "45"))
        total_timeout_s = float(os.getenv("SSE_TOTAL_TIMEOUT_S", "600"))

        send_stream, recv_stream = anyio.create_memory_object_stream[str](100)
        last_sent_at = time.monotonic()
        completed = False

        async def _send(event: str) -> None:
            nonlocal last_sent_at
            try:
                await send_stream.send(event)
            except Exception:
                return
            last_sent_at = time.monotonic()

        async def _producer():
            nonlocal completed
            try:
                async with anyio.fail_after(total_timeout_s):
                    async for event in run_multi_agent_chat_stream(
                        user_query=body.message,
                        deep_thinking=body.deep_thinking,
                        use_rag=body.use_rag,
                        intent=intent,
                        collected_info=body.collected_info,
                        skip_guide=body.skip_guide,
                        request_id=request_id,
                    ):
                        if await request.is_disconnected():
                            break
                        await _send(event)
            except TimeoutError:
                payload = {
                    "request_id": request_id,
                    "code": "TIMEOUT",
                    "message": "处理超时，请重试",
                }
                await _send(f"event: error\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n")
            except Exception as e:
                payload = {
                    "request_id": request_id,
                    "code": "INTERNAL_ERROR",
                    "message": "系统错误",
                    "details": str(e),
                }
                await _send(f"event: error\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n")
            finally:
                completed = True
                await send_stream.aclose()

        async def _heartbeat():
            nonlocal completed
            while not completed:
                await anyio.sleep(min(heartbeat_interval_s, 1.0))
                now = time.monotonic()
                if now - last_sent_at >= heartbeat_interval_s:
                    payload = {"request_id": request_id, "ts": datetime.now(timezone.utc).isoformat()}
                    await _send(f"event: heartbeat\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n")
                if now - last_sent_at >= idle_timeout_s:
                    payload = {
                        "request_id": request_id,
                        "code": "IDLE_TIMEOUT",
                        "message": "长时间无输出，请重试",
                    }
                    await _send(f"event: error\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n")
                    completed = True
                    await send_stream.aclose()
                    break

        async with anyio.create_task_group() as tg:
            tg.start_soon(_producer)
            tg.start_soon(_heartbeat)

        async with recv_stream:
            async for event in recv_stream:
                yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用nginx缓冲
            "X-Request-Id": request_id,
        },
    )


@app.get("/api/agents")
async def get_agents():
    """获取可用的智能体列表"""
    return {
        "agents": [
            {
                "id": "coordinator",
                "name": "协调员",
                "description": "负责任务分配和结果整合",
                "icon": "🎯",
            },
            {
                "id": "rag",
                "name": "检索员",
                "description": "负责从知识库检索相关信息",
                "icon": "📚",
            },
            {
                "id": "researcher",
                "name": "研究员",
                "description": "负责信息收集和研究",
                "icon": "🔍",
            },
            {
                "id": "analyst",
                "name": "分析师",
                "description": "负责深度分析和洞察",
                "icon": "📊",
            },
            {
                "id": "writer",
                "name": "撰稿人",
                "description": "负责生成最终回答",
                "icon": "✍️",
            },
        ]
    }


@app.get("/api/skills")
async def get_skills():
    return {"skills": [s.__dict__ for s in skill_registry.list()]}


# ==================== RAG 知识库管理 API ====================


@app.post("/api/knowledge/upload")
async def upload_document(
    file: UploadFile = File(...),
    business_line: str = Form("default"),
    access: str = Form("public"),
):
    """上传文档到知识库

    支持的文件类型: .txt, .md, .pdf, .docx
    """
    from app.rag.document_loader import DocumentProcessor
    from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service

    try:
        # 检查文件类型
        supported_types = DocumentProcessor.get_supported_types()
        file_ext = (
            "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""
        )

        if file_ext not in supported_types:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file_ext}，支持的类型: {supported_types}",
            )

        # 读取文件内容
        content = await file.read()

        # 加载文档
        documents = await DocumentProcessor.load_from_bytes(
            content,
            file.filename,
            extra_metadata={"business_line": business_line, "access": access},
        )

        # 添加到向量存储
        ids = vector_store_service.add_documents(documents)

        return {
            "success": True,
            "message": f"文档 {file.filename} 上传成功",
            "chunks_added": len(ids),
            "filename": file.filename,
            "business_line": business_line,
            "access": access,
        }

    except KnowledgeBaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/knowledge/text")
async def add_text_knowledge(request: dict):
    """添加文本到知识库"""
    from app.rag.document_loader import DocumentProcessor
    from app.rag.langextract_service import langextract_service
    from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service

    try:
        text = request.get("text", "")
        source = request.get("source", "手动添加")
        business_line = request.get("business_line", "default")
        access = request.get("access", "public")

        if not text:
            raise HTTPException(status_code=400, detail="文本内容不能为空")

        # 创建文档
        doc = DocumentProcessor.create_document_from_text(
            text,
            {
                "source": source,
                "business_line": business_line,
                "access": access,
            },
        )
        tags = await anyio.to_thread.run_sync(
            langextract_service.extract_document_tags, text
        )
        if isinstance(tags, dict):
            if tags.get("keywords"):
                doc.metadata["keywords"] = tags.get("keywords")
            if tags.get("entities"):
                doc.metadata["entities"] = tags.get("entities")

        # 添加到向量存储
        ids = vector_store_service.add_documents([doc])

        return {"success": True, "message": "文本添加成功", "chunks_added": len(ids)}

    except KnowledgeBaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/knowledge/stats")
async def get_knowledge_stats():
    """获取知识库统计信息"""
    from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service

    try:
        stats = vector_store_service.get_collection_stats()
        return {"success": True, "stats": stats}
    except KnowledgeBaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/knowledge/clear")
async def clear_knowledge():
    """清空知识库"""
    from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service

    try:
        vector_store_service.clear_collection()
        return {"success": True, "message": "知识库已清空"}
    except KnowledgeBaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/knowledge/search")
async def search_knowledge(query: str, k: int = 4):
    """搜索知识库"""
    from app.rag.retriever import rag_service

    try:
        results = rag_service.retrieve(query, k=k)
        return {"success": True, "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)
