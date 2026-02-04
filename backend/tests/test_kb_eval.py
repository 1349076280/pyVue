import os

import pytest


def test_kb_minimal_eval(tmp_path, monkeypatch):
    if os.getenv("RUN_KB_EVAL", "0").lower() not in ("1", "true", "yes"):
        pytest.skip("RUN_KB_EVAL 未开启")

    monkeypatch.setenv("RAG_CHROMA_DIR", str(tmp_path / "chroma_db"))
    monkeypatch.setenv("RAG_LOCAL_FILES_ONLY", os.getenv("RAG_LOCAL_FILES_ONLY", "1"))

    from langchain_core.documents import Document

    from app.rag.retriever import rag_service
    from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service

    try:
        vector_store_service.get_collection_stats()
    except KnowledgeBaseUnavailableError as e:
        pytest.skip(str(e))

    vector_store_service.clear_collection()

    docs = [
        Document(
            page_content="多智能体架构概览（KG-DEMO-001）：协调员/抽取器/检索员/研究员/分析师/撰稿人。",
            metadata={"source": "sample_knowledge/01_项目概览.md", "business_line": "demo", "access": "public"},
        ),
        Document(
            page_content="SSE 事件：agent_start/agent_chunk/agent_end/workflow_end（SSE-EVENT-AGENT-CHUNK）。",
            metadata={"source": "sample_knowledge/02_API速查.md", "business_line": "demo", "access": "public"},
        ),
        Document(
            page_content="业务规则口径样例（KG-DEMO-003）：金额口径、时间口径、优先级规则。",
            metadata={"source": "sample_knowledge/03_业务规则与口径.txt", "business_line": "demo", "access": "public"},
        ),
        Document(
            page_content="FAQ（KG-DEMO-004）：如何开启知识库、如何查看命中、如何处理未识别意图。",
            metadata={"source": "sample_knowledge/04_常见问题FAQ.md", "business_line": "demo", "access": "public"},
        ),
        Document(
            page_content="故障排查（KG-DEMO-005）：SSE 断流、嵌入模型不可用、Chroma 初始化失败。",
            metadata={"source": "sample_knowledge/05_故障排查手册.txt", "business_line": "demo", "access": "public"},
        ),
        Document(
            page_content="术语表（KG-DEMO-006）：request_id、trace_id、chunk、embedding、rerank。",
            metadata={"source": "sample_knowledge/06_术语表.md", "business_line": "demo", "access": "public"},
        ),
    ]

    vector_store_service.add_documents(docs)

    cases = [
        ("什么是 KG-DEMO-001", "KG-DEMO-001"),
        ("SSE-EVENT-AGENT-CHUNK 代表什么", "SSE-EVENT-AGENT-CHUNK"),
        ("KG-DEMO-003 的规则口径有哪些", "KG-DEMO-003"),
        ("KG-DEMO-004 FAQ 有哪些内容", "KG-DEMO-004"),
        ("KG-DEMO-005 如何排查 SSE 断流", "KG-DEMO-005"),
        ("KG-DEMO-006 术语里有哪些", "KG-DEMO-006"),
        ("request_id 是什么（KG-DEMO-006）", "request_id"),
        ("trace_id 作用是什么（KG-DEMO-006）", "trace_id"),
        ("embedding 是什么（KG-DEMO-006）", "embedding"),
        ("rerank 是什么（KG-DEMO-006）", "rerank"),
        ("协调员做什么（KG-DEMO-001）", "协调员"),
        ("抽取器做什么（KG-DEMO-001）", "抽取器"),
        ("检索员做什么（KG-DEMO-001）", "检索员"),
        ("研究员做什么（KG-DEMO-001）", "研究员"),
        ("分析师做什么（KG-DEMO-001）", "分析师"),
        ("撰稿人做什么（KG-DEMO-001）", "撰稿人"),
        ("workflow_end 是什么（SSE-EVENT-AGENT-CHUNK）", "workflow_end"),
        ("agent_chunk 是什么（SSE-EVENT-AGENT-CHUNK）", "agent_chunk"),
        ("如何处理未识别意图（KG-DEMO-004）", "未识别"),
        ("Chroma 初始化失败怎么办（KG-DEMO-005）", "Chroma"),
    ]

    hit = 0
    for query, expected in cases:
        results = rag_service.retrieve(query, k=4)
        if any(expected in (r.get("content") or "") for r in results):
            hit += 1

    hit_rate = hit / max(len(cases), 1)
    assert hit_rate >= 0.8
