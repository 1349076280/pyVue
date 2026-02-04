"""LangGraph 多智能体工作流 - 支持流式输出和RAG"""

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, TypedDict

import anyio
from langgraph.graph import END, StateGraph

from app.agents.agents import (
    AnalystAgent,
    CoordinatorAgent,
    GuideAgent,
    RAGAgent,
    ReasoningAgent,
    ResearcherAgent,
    WriterAgent,
)
from app.rag.langextract_service import langextract_service
from app.rag.retriever import rag_service
from app.skills import SkillRegistry, register_builtin_skills
from app.skills.preset_prompts import register_preset_skills


class AgentState(TypedDict):
    """智能体状态定义"""

    request_id: str
    user_query: str
    history: List[Dict[str, str]]
    rag_query: str
    is_complex: bool
    coordination_complete: bool
    research_result: str
    analysis_result: str
    final_response: str
    agent_responses: List[Dict[str, str]]
    extraction_payload: Dict[str, Any]
    extraction_html: str
    # RAG 相关状态
    rag_context: str
    rag_result: str
    has_knowledge: bool
    # 配置状态
    deep_thinking: bool
    use_rag: bool
    # 引导状态
    intent: str
    collected_info: str
    skill_id: str
    skill_payload: Dict[str, Any]
    _skills_index: List[Dict[str, Any]]


# 创建智能体实例
coordinator = CoordinatorAgent()
researcher = ResearcherAgent()
analyst = AnalystAgent()
writer = WriterAgent()
rag_agent = RAGAgent()
guide_agent = GuideAgent()
reasoner = ReasoningAgent()

skill_registry = SkillRegistry()
register_builtin_skills(skill_registry)
register_preset_skills(skill_registry)

logger = logging.getLogger("app.workflow")


def _json_log(event: str, request_id: str, **fields: Any) -> None:
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "request_id": request_id,
        **fields,
    }
    try:
        logger.info(json.dumps(payload, ensure_ascii=False))
    except Exception:
        logger.info(str(payload))


def _chunk_html(html: str, size: int = 800) -> List[str]:
    if not html:
        return []
    chunks: List[str] = []
    i = 0
    n = len(html)
    while i < n:
        chunks.append(html[i : i + size])
        i += size
    return chunks


async def coordinate_node(state: AgentState) -> AgentState:
    """协调员节点"""
    return await coordinator.process(state)


async def rag_node(state: AgentState) -> AgentState:
    """RAG 检索节点"""
    user_query = state.get("rag_query") or state.get("user_query", "")

    # 检索知识库
    rag_context = rag_service.format_context(user_query)

    # 更新状态
    state["rag_context"] = rag_context
    state["has_knowledge"] = bool(rag_context)

    return await rag_agent.process(state)


async def research_node(state: AgentState) -> AgentState:
    """研究员节点"""
    return await researcher.process(state)


async def analyze_node(state: AgentState) -> AgentState:
    """分析师节点"""
    return await analyst.process(state)


async def reason_node(state: AgentState) -> AgentState:
    """推理智能体节点"""
    return await reasoner.process(state)


async def write_node(state: AgentState) -> AgentState:
    """撰稿人节点"""
    return await writer.process(state)


def should_research(state: AgentState) -> str:
    """决定是否需要深入研究或使用RAG"""
    user_query = state.get("rag_query") or state.get("user_query", "")
    use_rag = state.get("use_rag", True)
    deep_thinking = state.get("deep_thinking", True)

    # 检查知识库中是否有相关信息
    has_relevant_docs = False
    if use_rag:
        has_relevant_docs = rag_service.has_relevant_documents(user_query)

    if has_relevant_docs:
        return "rag"
    elif deep_thinking:
        return "reason"
    elif state.get("is_complex", False):
        return "research"
    else:
        return "write"


def _augment_rag_query(user_query: str, payload: Dict[str, Any]) -> str:
    items = payload.get("items", []) or []
    terms = []
    for item in items:
        if item.get("class") not in ("entity", "keyword"):
            continue
        text = item.get("text")
        if isinstance(text, str) and text.strip():
            terms.append(text.strip())

    if not terms:
        return user_query

    uniq = []
    seen = set()
    for t in terms:
        if t in seen:
            continue
        seen.add(t)
        uniq.append(t)

    if not uniq:
        return user_query
    return user_query + " " + " ".join(uniq)


def create_multi_agent_graph() -> StateGraph:
    """创建多智能体工作流图"""
    workflow = StateGraph(AgentState)

    workflow.add_node("coordinate", coordinate_node)
    workflow.add_node("rag", rag_node)
    workflow.add_node("research", research_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("reason", reason_node)
    workflow.add_node("write", write_node)

    workflow.set_entry_point("coordinate")

    workflow.add_conditional_edges(
        "coordinate",
        should_research,
        {"rag": "rag", "reason": "reason", "research": "research", "write": "write"},
    )

    # RAG 路径：RAG -> 撰稿人
    workflow.add_edge("rag", "write")

    # 推理路径：推理智能体 -> 撰稿人 (或者直接结束，如果它已经生成了最终回答)
    # 这里我们让推理智能体生成最终回答，但为了保持一致性，也可以经过Writer
    # 不过 ReasoningAgent 的 prompt 已经包含了生成最终回答的要求
    workflow.add_edge("reason", END)

    # 研究路径：研究员 -> 分析师 -> 撰稿人
    workflow.add_edge("research", "analyze")
    workflow.add_edge("analyze", "write")

    workflow.add_edge("write", END)

    return workflow.compile()


multi_agent_graph = create_multi_agent_graph()


async def run_multi_agent_chat(
    user_query: str,
    history: List[Dict[str, str]] = None,
    deep_thinking: bool = True,
    use_rag: bool = True,
    intent: str = "",
    request_id: str = "",
) -> Dict[str, Any]:
    """运行多智能体对话（非流式）"""
    if history is None:
        history = []

    started = time.perf_counter()
    extraction = await langextract_service.extract_chat_html(
        user_query, fallback_intent=intent
    )
    extraction_payload = extraction.get("payload", {}) or {}
    extraction_html = extraction.get("html", "") or ""
    rag_query = _augment_rag_query(user_query, extraction_payload)

    initial_state: AgentState = {
        "request_id": request_id,
        "user_query": user_query,
        "rag_query": rag_query,
        "history": history,
        "is_complex": False,
        "coordination_complete": False,
        "research_result": "",
        "analysis_result": "",
        "final_response": "",
        "agent_responses": (
            [{"agent": "extractor", "content": extraction_html}]
            if extraction_html
            else []
        ),
        "extraction_payload": extraction_payload,
        "extraction_html": extraction_html,
        "rag_context": "",
        "rag_result": "",
        "has_knowledge": False,
        "deep_thinking": deep_thinking,
        "use_rag": use_rag,
        "skill_id": "",
        "skill_payload": {},
        "_skills_index": [],
    }

    final_state = await multi_agent_graph.ainvoke(initial_state)
    _json_log(
        "workflow.complete",
        request_id=request_id,
        duration_ms=int((time.perf_counter() - started) * 1000),
        is_complex=final_state.get("is_complex", False),
        has_knowledge=final_state.get("has_knowledge", False),
        final_chars=len(final_state.get("final_response", "") or ""),
    )

    return {
        "responses": final_state.get("agent_responses", []),
        "final_response": final_state.get("final_response", ""),
        "is_complex": final_state.get("is_complex", False),
        "extraction": final_state.get("extraction_payload", {}),
        "extraction_html": final_state.get("extraction_html", ""),
    }


async def run_multi_agent_chat_stream(
    user_query: str,
    history: List[Dict[str, str]] = None,
    deep_thinking: bool = True,
    use_rag: bool = True,
    intent: str = "",
    collected_info: str = "",
    skip_guide: bool = False,
    request_id: str = "",
) -> AsyncGenerator[str, None]:
    """运行多智能体对话（流式输出）

    使用 SSE 格式输出，每个事件格式：
    event: <event_type>
    data: <json_data>

    事件类型：
    - agent_start: 智能体开始处理
    - agent_chunk: 智能体输出内容块
    - agent_end: 智能体处理完成
    - workflow_end: 工作流结束
    """
    if history is None:
        history = []

    def _sse(event_type: str, data: Dict[str, Any]) -> str:
        payload = {"request_id": request_id, **(data or {})}
        return f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    total_started = time.perf_counter()
    yield _sse(
        "meta",
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "deep_thinking": deep_thinking,
            "use_rag": use_rag,
        },
    )

    # 0. 引导模式检查
    if (intent in ["创作", "Creation", "creation"] or collected_info) and not skip_guide:
        yield _sse("agent_start", {"agent": "guide", "message": "正在分析需求完整性..."})
        
        guide_started = time.perf_counter()
        analysis = await guide_agent.analyze(user_query, collected_info)
        _json_log(
            "guide.analyze",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - guide_started) * 1000),
            is_ready=analysis.get("is_ready", False),
            input_chars=len(user_query),
            collected_chars=len(collected_info or ""),
        )
        
        if not analysis.get("is_ready", False):
            # 需求不完整，返回问题
            prompt = analysis.get("prompt", "请选择一个选项继续：")
            yield _sse("agent_chunk", {"agent": "guide", "chunk": prompt})
            yield _sse("agent_end", {"agent": "guide", "payload": analysis})
            # 特殊结束标记，表示处于引导中
            yield _sse("workflow_end", {"message": "guided", "payload": analysis})
            return
        else:
            # 需求完整，更新 query 并继续
            yield _sse("agent_start", {"agent": "guide", "message": "需求已明确，开始生成..."})
            # 将收集到的信息附加到查询中
            if collected_info:
                user_query = f"{user_query}\n\n【详细需求上下文】\n{collected_info}"
    elif skip_guide:
        defaults = "写作风格：专业、简洁；篇幅：中等；结构：要点+步骤；输出：HTML；尽量给出可执行的下一步"
        if collected_info:
            user_query = f"{user_query}\n\n【详细需求上下文】\n{collected_info}\n\n【快速默认要求】\n{defaults}"
        else:
            user_query = f"{user_query}\n\n【快速默认要求】\n{defaults}"

    state: AgentState = {
        "request_id": request_id,
        "user_query": user_query,
        "rag_query": user_query,
        "history": history,
        "is_complex": False,
        "coordination_complete": False,
        "research_result": "",
        "analysis_result": "",
        "final_response": "",
        "agent_responses": [],
        "extraction_payload": {},
        "extraction_html": "",
        "rag_context": "",
        "rag_result": "",
        "has_knowledge": False,
        "deep_thinking": deep_thinking,
        "use_rag": use_rag,
        "intent": intent,
        "collected_info": collected_info,
        "skill_id": "",
        "skill_payload": {},
        "_skills_index": [],
    }

    # 1. 协调员判断复杂度和知识库相关性
    yield _sse("agent_start", {"agent": "extractor", "message": "正在进行结构化抽取..."})
    yield _sse("agent_start", {"agent": "coordinator", "message": "正在分析问题..."})

    extraction_result = {}
    coord_state = None

    async def _run_extract():
        nonlocal extraction_result
        started = time.perf_counter()
        fallback_intent = state.get("intent") or ""
        extraction_result = await langextract_service.extract_chat_html(
            user_query, fallback_intent=fallback_intent
        )
        _json_log(
            "extractor.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - started) * 1000),
            input_chars=len(user_query),
        )

    async def _run_coord():
        nonlocal coord_state
        started = time.perf_counter()
        coord_state = await coordinator.process(state)
        _json_log(
            "coordinator.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    async with anyio.create_task_group() as tg:
        tg.start_soon(_run_extract)
        tg.start_soon(_run_coord)

    if coord_state is not None:
        state = coord_state
    is_complex = state.get("is_complex", False)

    extraction_payload = extraction_result.get("payload", {}) or {}
    extraction_html = extraction_result.get("html", "") or ""
    state["extraction_payload"] = extraction_payload
    state["extraction_html"] = extraction_html
    state["rag_query"] = _augment_rag_query(user_query, extraction_payload)

    if extraction_html:
        yield _sse("agent_chunk", {"agent": "extractor", "chunk": extraction_html})
    yield _sse("agent_end", {"agent": "extractor", "payload": extraction_payload})

    # 检查知识库相关性
    user_query = state.get("rag_query") or state.get("user_query", "")
    has_relevant_docs = False
    if use_rag:
        has_relevant_docs = rag_service.has_relevant_documents(user_query)

    _json_log(
        "rag.relevance",
        request_id=request_id,
        has_relevant_docs=has_relevant_docs,
        query_chars=len(user_query),
    )
    yield _sse(
        "agent_end",
        {"agent": "coordinator", "is_complex": is_complex, "has_knowledge": has_relevant_docs},
    )

    state["_skills_index"] = [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "icon": s.icon,
            "priority": s.priority,
        }
        for s in skill_registry.list()
    ]

    selected_skill = skill_registry.pick(state)
    if selected_skill is not None:
        state["skill_id"] = selected_skill.info.id
        yield _sse(
            "agent_start",
            {
                "agent": selected_skill.info.id,
                "message": f"正在执行技能：{selected_skill.info.name}...",
            },
        )
        result = await selected_skill.run(state)
        if result.state_updates:
            state.update(result.state_updates)
        if result.payload:
            state["skill_payload"] = result.payload
        for part in _chunk_html(result.content, 800):
            yield _sse("agent_chunk", {"agent": selected_skill.info.id, "chunk": part})
        yield _sse(
            "agent_end",
            {"agent": selected_skill.info.id, "payload": result.payload or {}},
        )
        if result.skip_writer:
            _json_log(
                "workflow.complete",
                request_id=request_id,
                duration_ms=int((time.perf_counter() - total_started) * 1000),
                ended_by="skill",
                skill=selected_skill.info.id,
            )
            yield _sse("workflow_end", {"message": "complete", "skill": selected_skill.info.id})
            return

    # 2. 根据复杂度和知识库相关性决定工作流
    should_run_writer = True
    
    if has_relevant_docs:
        # RAG 路径：使用知识库信息
        yield _sse("agent_start", {"agent": "rag", "message": "正在检索知识库..."})

        # 检索知识库
        rag_started = time.perf_counter()
        rag_hits = rag_service.retrieve(user_query, k=4)
        _json_log(
            "rag.retrieve",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - rag_started) * 1000),
            hit_count=len(rag_hits),
        )
        rag_context = rag_service.format_context(user_query)
        state["rag_context"] = rag_context
        state["has_knowledge"] = True

        # RAG 智能体处理
        rag_content = ""
        async for chunk in rag_agent.process_stream(state):
            rag_content += chunk
            yield _sse("agent_chunk", {"agent": "rag", "chunk": chunk})

        state["rag_result"] = rag_content
        yield _sse("agent_end", {"agent": "rag"})
        
    elif deep_thinking:
        # 深度思考路径：推理智能体 -> 结束 (不经过撰稿人)
        should_run_writer = False
        yield _sse("agent_start", {"agent": "reasoner", "message": "正在深度思考与推理..."})
        
        reason_content = ""
        reason_started = time.perf_counter()
        async for chunk in reasoner.process_stream(state):
            reason_content += chunk
            yield _sse("agent_chunk", {"agent": "reasoner", "chunk": chunk})
            
        state["final_response"] = reason_content
        _json_log(
            "reasoner.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - reason_started) * 1000),
            output_chars=len(reason_content),
        )
        yield _sse("agent_end", {"agent": "reasoner"})

    elif is_complex:
        # 复杂问题：研究员 -> 分析师 -> 撰稿人
        # 研究员
        yield _sse("agent_start", {"agent": "researcher", "message": "研究员正在收集信息..."})

        research_content = ""
        research_started = time.perf_counter()
        async for chunk in researcher.process_stream(state):
            research_content += chunk
            yield _sse("agent_chunk", {"agent": "researcher", "chunk": chunk})

        state["research_result"] = research_content
        _json_log(
            "researcher.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - research_started) * 1000),
            output_chars=len(research_content),
        )
        yield _sse("agent_end", {"agent": "researcher"})

        # 分析师
        yield _sse("agent_start", {"agent": "analyst", "message": "分析师正在深度分析..."})

        analysis_content = ""
        analysis_started = time.perf_counter()
        async for chunk in analyst.process_stream(state):
            analysis_content += chunk
            yield _sse("agent_chunk", {"agent": "analyst", "chunk": chunk})

        state["analysis_result"] = analysis_content
        _json_log(
            "analyst.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - analysis_started) * 1000),
            output_chars=len(analysis_content),
        )
        yield _sse("agent_end", {"agent": "analyst"})

    # 3. 撰稿人生成最终回答 (仅在非推理模式下执行)
    if should_run_writer:
        yield _sse("agent_start", {"agent": "writer", "message": "撰稿人正在生成回答..."})

        final_content = ""
        writer_started = time.perf_counter()
        async for chunk in writer.process_stream(state):
            final_content += chunk
            yield _sse("agent_chunk", {"agent": "writer", "chunk": chunk})

        _json_log(
            "writer.complete",
            request_id=request_id,
            duration_ms=int((time.perf_counter() - writer_started) * 1000),
            output_chars=len(final_content),
        )
        yield _sse("agent_end", {"agent": "writer"})

    # 4. 工作流结束

    # 4. 工作流结束
    _json_log(
        "workflow.complete",
        request_id=request_id,
        duration_ms=int((time.perf_counter() - total_started) * 1000),
        ended_by="workflow",
    )
    yield _sse("workflow_end", {"message": "complete"})
