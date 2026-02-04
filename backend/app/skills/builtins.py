import json
from typing import Any, Dict

from app.rag.retriever import rag_service

from .registry import SkillInfo, SkillRegistry, SkillResult


def _escape_html(text: str) -> str:
    text = text or ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


class DebugSkill:
    info = SkillInfo(
        id="skill:debug",
        name="调试信息",
        description="输出本轮解析到的 intent/抽取/路由等状态摘要",
        icon="🧪",
        priority=100,
    )

    def match(self, state: Dict[str, Any]) -> bool:
        q = str(state.get("user_query", "") or "").strip().lower()
        return q.startswith("/debug") or q.startswith("/skill debug") or q.startswith("/skill skill:debug")

    async def run(self, state: Dict[str, Any]) -> SkillResult:
        payload = {
            "intent": state.get("intent", ""),
            "deep_thinking": state.get("deep_thinking", True),
            "use_rag": state.get("use_rag", True),
            "is_complex": state.get("is_complex", False),
            "has_knowledge": state.get("has_knowledge", False),
            "rag_query": state.get("rag_query", ""),
            "extraction_payload": state.get("extraction_payload", {}),
        }
        content = "<pre>" + _escape_html(json.dumps(payload, ensure_ascii=False, indent=2)) + "</pre>"
        return SkillResult(content=content, payload=payload, skip_writer=True)


class SnippetsSkill:
    info = SkillInfo(
        id="skill:snippets",
        name="知识片段",
        description="仅检索知识库并输出可用片段（不做二次生成）",
        icon="📎",
        priority=60,
    )

    def match(self, state: Dict[str, Any]) -> bool:
        q = str(state.get("user_query", "") or "").strip().lower()
        return q.startswith("/snippets") or q.startswith("/skill snippets") or q.startswith("/skill skill:snippets")

    async def run(self, state: Dict[str, Any]) -> SkillResult:
        user_query = str(state.get("rag_query") or state.get("user_query") or "")
        ctx = rag_service.format_context(user_query)
        content = "<pre>" + _escape_html(ctx or "知识库暂无相关内容") + "</pre>"
        return SkillResult(
            content=content,
            payload={"rag_context": ctx},
            skip_writer=True,
            state_updates={"rag_context": ctx, "has_knowledge": bool(ctx)},
        )


class SkillsHelpSkill:
    info = SkillInfo(
        id="skill:help",
        name="技能帮助",
        description="列出可用技能与调用方式",
        icon="🧭",
        priority=50,
    )

    def match(self, state: Dict[str, Any]) -> bool:
        q = str(state.get("user_query", "") or "").strip().lower()
        return q in ("/skills", "/help", "/skill help", "/skill skill:help") or q.startswith("/skills ")

    async def run(self, state: Dict[str, Any]) -> SkillResult:
        items = state.get("_skills_index") or []
        if not items:
            return SkillResult(content="可用技能列表为空", payload={"skills": []}, skip_writer=True)

        lines = [
            "<div>",
            "<div><b>可用技能</b>（用 <code>/skill &lt;id&gt;</code> 或直接 <code>/&lt;short&gt;</code> 调用）</div>",
            "<ul>",
        ]
        for s in items:
            sid = _escape_html(str(s.get("id", "")))
            name = _escape_html(str(s.get("name", "")))
            desc = _escape_html(str(s.get("description", "")))
            icon = _escape_html(str(s.get("icon", "🛠️")))
            short = sid.replace("skill:", "")
            lines.append(
                f"<li>{icon} <b>{name}</b> <code>{sid}</code>（也可 <code>/{short}</code>） - {desc}</li>"
            )
        lines.extend(["</ul>", "</div>"])
        return SkillResult(content="".join(lines), payload={"skills": items}, skip_writer=True)


def register_builtin_skills(registry: SkillRegistry) -> None:
    registry.register(DebugSkill())
    registry.register(SnippetsSkill())
    registry.register(SkillsHelpSkill())

