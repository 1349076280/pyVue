import json
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings
from .registry import SkillInfo, SkillRegistry, SkillResult


class BaseLLMSkill:
    """基于 LLM 的通用技能基类"""

    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.MODEL_NAME,
            openai_api_key=settings.OPENAI_API_KEY,
            openai_api_base=settings.OPENAI_BASE_URL,
            temperature=0.3,  # 相对确定的输出
        )

    def _get_system_prompt(self) -> str:
        raise NotImplementedError

    def _get_triggers(self) -> list[str]:
        raise NotImplementedError

    def match(self, state: Dict[str, Any]) -> bool:
        q = str(state.get("user_query", "") or "").strip().lower()
        triggers = self._get_triggers()
        for t in triggers:
            if q.startswith(t + " ") or q == t:
                return True
        # 也可以支持 /skill <id> 形式，但这由 SkillRegistry 统一处理了 pick 逻辑
        # 这里主要处理简写指令
        return False

    def _extract_content(self, state: Dict[str, Any]) -> str:
        """提取除去指令后的内容"""
        q = str(state.get("user_query", "") or "").strip()
        triggers = self._get_triggers()
        for t in triggers:
            if q.lower().startswith(t + " "):
                return q[len(t) :].strip()
            elif q.lower() == t:
                # 如果只有指令，尝试使用最近一条消息或上下文
                # 这里简单处理：如果只有指令，返回空，让 LLM 处理（可能需要提示用户输入）
                return ""
        return q

    async def run(self, state: Dict[str, Any]) -> SkillResult:
        content = self._extract_content(state)
        
        # 如果有 RAG 检索结果，也可以附带给 LLM
        rag_context = state.get("rag_context", "")
        
        if not content and not rag_context:
             return SkillResult(
                content="请提供需要处理的内容。",
                skip_writer=True
            )

        messages = [
            SystemMessage(content=self._get_system_prompt()),
            HumanMessage(content=f"【待处理内容】：\n{content}\n\n" + (f"【参考上下文】：\n{rag_context}" if rag_context else ""))
        ]

        try:
            response = await self.llm.ainvoke(messages)
            result = response.content
            return SkillResult(
                content=result,
                skip_writer=True  # 我们已经生成了最终结果，不需要 Writer 再次润色
            )
        except Exception as e:
            return SkillResult(
                content=f"执行失败: {str(e)}",
                skip_writer=True
            )


class CodeReviewSkill(BaseLLMSkill):
    info = SkillInfo(
        id="skill:codereview",
        name="代码审查",
        description="专家级代码审查，发现 Bug 与改进点",
        icon="🧐",
        priority=80,
    )

    def _get_triggers(self) -> list[str]:
        return ["/review", "/cr", "/code_review"]

    def _get_system_prompt(self) -> str:
        return """你是一位资深软件架构师和代码审查专家。请对用户提供的代码进行严格的审查。
关注点：
1. 潜在的 Bug 和逻辑错误
2. 安全性漏洞
3. 性能瓶颈
4. 代码风格与可读性（遵循该语言的最佳实践）
5. 架构设计问题

输出格式：
请使用 Markdown 格式，包含以下部分：
- **总体评价**：简短的总结。
- **问题列表**：分点列出发现的问题，按严重程度排序（严重/中等/建议）。
- **改进建议**：针对问题的具体修改建议或重构方案。
- **重构示例**：（如果有必要）提供优化后的代码片段。
"""


class TranslatorSkill(BaseLLMSkill):
    info = SkillInfo(
        id="skill:translator",
        name="中英互译",
        description="高质量中英互译，信达雅",
        icon="🌐",
        priority=75,
    )

    def _get_triggers(self) -> list[str]:
        return ["/trans", "/fy", "/translate"]

    def _get_system_prompt(self) -> str:
        return """你是一位精通中英文的专业翻译家。
任务：
- 如果输入是中文，请将其翻译成地道、优雅的英文。
- 如果输入是英文，请将其翻译成流畅、准确的中文。

要求：
- 保持原意，但不要逐字翻译（直译），要符合目标语言的表达习惯（意译）。
- 保留原文的格式（如列表、代码块等）。
- 如果遇到专业术语，请使用最通用的标准译法。
- 如果输入包含代码，请保留代码原样，只翻译注释和文档。
"""


class SummarizerSkill(BaseLLMSkill):
    info = SkillInfo(
        id="skill:summary",
        name="内容摘要",
        description="生成结构清晰的文本摘要",
        icon="📝",
        priority=70,
    )

    def _get_triggers(self) -> list[str]:
        return ["/sum", "/zh", "/summary"]

    def _get_system_prompt(self) -> str:
        return """你是一位高效的内容分析师。请对用户提供的文本进行总结。

要求：
1. 提取核心观点和关键信息。
2. 去除冗余和无关细节。
3. 保持客观中立。
4. 结构清晰，建议使用列表或分层结构。
5. 篇幅控制在原文的 20% - 30% 左右（除非原文很短）。
"""


def register_preset_skills(registry: SkillRegistry) -> None:
    registry.register(CodeReviewSkill())
    registry.register(TranslatorSkill())
    registry.register(SummarizerSkill())
