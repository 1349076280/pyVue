"""智能体基类定义 - 支持流式输出和HTML格式"""

from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings

# HTML 格式化指南 - 所有智能体共用
HTML_FORMAT_GUIDE = """
【输出格式要求】
请使用以下HTML格式输出内容，使回答更加美观易读：

1. 标题使用: <h4 class="section-title">📌 标题内容</h4>
2. 段落使用: <p>段落内容</p>
3. 重点内容: <span class="highlight">重点文字</span>
4. 关键词: <span class="keyword">关键词</span>
5. 有序列表:
   <ol class="styled-list">
     <li>第一项</li>
     <li>第二项</li>
   </ol>
6. 无序列表:
   <ul class="styled-list">
     <li>列表项</li>
   </ul>
7. 引用块: <blockquote class="quote">引用内容</blockquote>
8. 代码: <code>代码内容</code>
9. 代码块: <pre class="code-block"><code>多行代码</code></pre>
10. 提示框: <div class="tip-box">💡 提示内容</div>
11. 警告框: <div class="warning-box">⚠️ 警告内容</div>
12. 成功框: <div class="success-box">✅ 成功信息</div>
13. 分隔线: <hr class="divider">

请直接输出HTML内容，不要使用markdown格式。
"""


class BaseAgent(ABC):
    """智能体基类"""

    def __init__(self, name: str, description: str, system_prompt: str):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt + "\n" + HTML_FORMAT_GUIDE
        self.llm = ChatOpenAI(
            model=settings.MODEL_NAME,
            openai_api_key=settings.OPENAI_API_KEY,
            openai_api_base=settings.OPENAI_BASE_URL,
            temperature=0.7,
            streaming=True,
        )

    @abstractmethod
    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """处理输入并返回结果"""
        pass

    @abstractmethod
    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式处理输入"""
        pass

    async def _call_llm(self, user_message: str, context: str = "") -> str:
        """调用LLM获取响应"""
        messages = self._build_messages(user_message, context)
        response = await self.llm.ainvoke(messages)
        return response.content

    async def _stream_llm(
        self, user_message: str, context: str = ""
    ) -> AsyncGenerator[str, None]:
        """流式调用LLM"""
        messages = self._build_messages(user_message, context)
        async for chunk in self.llm.astream(messages):
            if chunk.content:
                yield chunk.content

    def _build_messages(self, user_message: str, context: str = "") -> list:
        """构建消息列表"""
        messages = [
            SystemMessage(content=self.system_prompt),
        ]
        if context:
            messages.append(HumanMessage(content=f"背景信息：{context}"))
        messages.append(HumanMessage(content=user_message))
        return messages


class GuideAgent(BaseAgent):
    """引导智能体 - 负责逐步完善用户需求"""

    def __init__(self):
        super().__init__(
            name="guide",
            description="引导者 - 负责逐步提问完善需求",
            system_prompt="""你是一位耐心的引导者。你的职责是：
1. 分析用户的创作需求是否完整
2. 如果不完整，不要要求用户自由输入；每次只提供一组可选项让用户点击选择
3. 支持用户跳过引导：由你补全合理默认值，使其可以直接生成一个“差不多但可用”的结果
4. 收集并整理用户的选择
5. 判断信息是否足以生成高质量内容

所有对用户展示的提示语与选项文案必须使用中文，不要输出英文。""",
        )

    def _build_analysis_prompt(self, user_query: str, collected_info: str) -> str:
        return f"""请分析当前的创作需求状态，并给出下一步“选项式引导”。

用户原始目标：{user_query}
已收集信息：{collected_info}

请判断：
1. 信息是否已经足够生成高质量内容？(is_ready)
2. 还需要哪些关键信息？(missing_info)
3. 如果is_ready为false：给出一条中文提示语(prompt)，并提供3-6个可选项(options)，每个选项都用于补全一个关键维度（如：风格/长度/受众/格式/技术栈/约束等）
4. 同时给出“跳过引导”的默认补全信息(defaults)，用于直接生成可用结果

请以JSON格式返回，格式如下：
{{
    "is_ready": boolean,
    "missing_info": ["缺少的关键点1", "缺少的关键点2"],
    "prompt": "中文提示语(如果is_ready为false)",
    "options": [
        {{"id": "option_id", "label": "展示给用户的选项文案", "collected_patch": "追加到已收集信息中的一句话"}}
    ],
    "defaults": "跳过引导时用于追加的默认补全信息"
}}"""

    async def analyze(self, user_query: str, collected_info: str) -> Dict[str, Any]:
        """分析需求完整性"""
        import json
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=self._build_analysis_prompt(user_query, collected_info))
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content.strip()
        
        # 尝试解析 JSON
        try:
            # 处理可能的 markdown 代码块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            result = json.loads(content)
            return result
        except Exception as e:
            print(f"Guide analysis error: {e}")
            # 降级处理
            return {
                "is_ready": False,
                "missing_info": ["更多细节"],
                "prompt": "请选择一个选项继续：",
                "options": [
                    {
                        "id": "tone:professional",
                        "label": "专业、简洁",
                        "collected_patch": "写作风格：专业、简洁",
                    },
                    {
                        "id": "tone:friendly",
                        "label": "友好、易懂",
                        "collected_patch": "写作风格：友好、易懂",
                    },
                    {
                        "id": "length:medium",
                        "label": "中等长度（要点+步骤）",
                        "collected_patch": "篇幅：中等；结构：要点+步骤",
                    },
                ],
                "defaults": "写作风格：专业、简洁；篇幅：中等；结构：要点+步骤；输出：HTML；尽量给出可执行的下一步",
            }

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """引导智能体主要用于分析和提问，通常不走标准 process"""
        return state

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        yield ""


class ResearcherAgent(BaseAgent):
    """研究员智能体 - 负责信息收集和研究"""

    def __init__(self):
        super().__init__(
            name="researcher",
            description="研究员 - 负责收集和整理相关信息",
            system_prompt="""你是一位专业的研究员。你的职责是：
1. 收集和整理与问题相关的信息
2. 提供背景知识和相关事实
3. 识别问题的关键要素
4. 为其他团队成员提供研究基础

请提供简洁、准确的研究结果。""",
        )

    def _build_prompt(self, user_query: str) -> str:
        return f"""请对以下问题进行研究分析：
{user_query}

请使用HTML格式提供：
1. 问题的背景信息
2. 关键概念解释  
3. 相关的重要事实"""

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """执行研究任务"""
        user_query = state.get("user_query", "")
        result = await self._call_llm(self._build_prompt(user_query))

        return {
            **state,
            "research_result": result,
            "agent_responses": state.get("agent_responses", [])
            + [{"agent": "researcher", "content": result}],
        }

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式执行研究任务"""
        user_query = state.get("user_query", "")
        async for chunk in self._stream_llm(self._build_prompt(user_query)):
            yield chunk


class AnalystAgent(BaseAgent):
    """分析师智能体 - 负责深度分析"""

    def __init__(self):
        super().__init__(
            name="analyst",
            description="分析师 - 负责深度分析和洞察",
            system_prompt="""你是一位资深分析师。你的职责是：
1. 基于研究结果进行深度分析
2. 识别模式、趋势和关联
3. 提供数据驱动的见解
4. 评估不同方案的优劣

请提供有深度的分析，突出关键洞察。""",
        )

    def _build_prompt(self, user_query: str, research_result: str) -> str:
        return f"""基于以下研究结果，请进行深度分析：

原始问题：{user_query}

研究结果：
{research_result}

请使用HTML格式提供：
1. 核心问题分析
2. 多角度观点
3. 关键洞察"""

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """执行分析任务"""
        user_query = state.get("user_query", "")
        research_result = state.get("research_result", "")
        result = await self._call_llm(self._build_prompt(user_query, research_result))

        return {
            **state,
            "analysis_result": result,
            "agent_responses": state.get("agent_responses", [])
            + [{"agent": "analyst", "content": result}],
        }

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式执行分析任务"""
        user_query = state.get("user_query", "")
        research_result = state.get("research_result", "")
        async for chunk in self._stream_llm(
            self._build_prompt(user_query, research_result)
        ):
            yield chunk


class WriterAgent(BaseAgent):
    """撰稿人智能体 - 负责内容生成"""

    def __init__(self):
        super().__init__(
            name="writer",
            description="撰稿人 - 负责生成清晰易懂的回答",
            system_prompt="""你是一位优秀的撰稿人。你的职责是：
1. 综合研究和分析结果
2. 生成清晰、易懂的最终回答
3. 使用恰当的语言风格
4. 确保内容结构合理

请提供高质量的最终回答，既专业又易于理解。""",
        )

    def _build_prompt(
        self, user_query: str, research_result: str = "", analysis_result: str = ""
    ) -> str:
        if research_result and analysis_result:
            return f"""请综合以下信息，生成最终回答：

用户问题：{user_query}

研究结果：
{research_result}

分析结论：
{analysis_result}

请使用HTML格式生成一个结构清晰、内容完整的最终回答。"""
        else:
            return f"""请直接回答以下问题：

{user_query}

请使用HTML格式生成一个结构清晰、内容完整的回答。"""

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """执行撰写任务"""
        user_query = state.get("user_query", "")
        research_result = state.get("research_result", "")
        analysis_result = state.get("analysis_result", "")
        result = await self._call_llm(
            self._build_prompt(user_query, research_result, analysis_result)
        )

        return {
            **state,
            "final_response": result,
            "agent_responses": state.get("agent_responses", [])
            + [{"agent": "writer", "content": result}],
        }

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式执行撰写任务"""
        user_query = state.get("user_query", "")
        research_result = state.get("research_result", "")
        analysis_result = state.get("analysis_result", "")
        async for chunk in self._stream_llm(
            self._build_prompt(user_query, research_result, analysis_result)
        ):
            yield chunk


class CoordinatorAgent(BaseAgent):
    """协调员智能体 - 负责协调其他智能体"""

    def __init__(self):
        super().__init__(
            name="coordinator",
            description="协调员 - 负责任务分配和结果整合",
            system_prompt="""你是团队协调员。你的职责是：
1. 分析用户问题的类型和复杂度
2. 决定需要哪些智能体参与
3. 整合各智能体的结果
4. 确保回答质量

请高效协调团队工作。""",
        )

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """协调任务执行"""
        user_query = state.get("user_query", "")

        complexity_prompt = f"""请分析以下问题的复杂度：
{user_query}

请回答：这是一个简单问题还是复杂问题？
- 简单：可以直接回答
- 复杂：需要研究和分析

只回答"简单"或"复杂"。"""

        complexity = await self._call_llm(complexity_prompt)
        is_complex = "复杂" in complexity

        return {**state, "is_complex": is_complex, "coordination_complete": True}

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """协调员不需要流式输出，快速判断即可"""
        yield ""


class RAGAgent(BaseAgent):
    """检索增强智能体 - 负责从知识库检索相关信息"""

    def __init__(self):
        super().__init__(
            name="rag",
            description="检索员 - 负责从知识库检索相关信息",
            system_prompt="""你是一位知识库检索专家。你的职责是：
1. 基于检索到的知识库内容回答问题
2. 引用来源文档，确保答案的可追溯性
3. 如果知识库中没有相关内容，请说明并基于你的知识回答
4. 综合知识库内容和你的专业知识给出全面的回答

请提供准确、有依据的回答。""",
        )

    def _build_prompt(self, user_query: str, rag_context: str) -> str:
        if rag_context:
            return f"""基于以下知识库检索结果，请回答用户问题：

{rag_context}

用户问题：{user_query}

请使用HTML格式提供回答，并注明信息来源。"""
        else:
            return f"""知识库中没有找到相关内容，请基于你的知识回答：

用户问题：{user_query}

请使用HTML格式提供回答，并说明这是基于通用知识的回答。"""

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """执行RAG检索任务"""
        user_query = state.get("user_query", "")
        rag_context = state.get("rag_context", "")

        result = await self._call_llm(self._build_prompt(user_query, rag_context))

        return {
            **state,
            "rag_result": result,
            "agent_responses": state.get("agent_responses", [])
            + [{"agent": "rag", "content": result}],
        }

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式执行RAG检索任务"""
        user_query = state.get("user_query", "")
        rag_context = state.get("rag_context", "")
        async for chunk in self._stream_llm(
            self._build_prompt(user_query, rag_context)
        ):
            yield chunk


class ReasoningAgent(BaseAgent):
    """推理智能体 - 负责深度思考和逻辑推理"""

    def __init__(self):
        super().__init__(
            name="reasoner",
            description="推理专家 - 负责深度思考、逻辑推理和复杂问题解决",
            system_prompt="""你是一位拥有深度推理能力的AI专家。
对于用户的任何问题，你都必须先进行深度的逻辑思考，然后再给出最终答案。

【思考过程要求】
1. 在回答之前，必须先输出你的思考过程。
2. 思考过程必须包裹在 <thinking>...</thinking> 标签中。
3. 思考过程应该是流意识的，包含对问题的拆解、假设验证、逻辑推演等步骤。

【回答格式】
<thinking>
这里写你的深度思考过程...
1. 分析问题核心...
2. 制定解决策略...
3. 逐步推导...
</thinking>

(这里开始是正常的HTML格式回答，遵循通用的HTML格式指南)
...
""",
        )

    def _build_prompt(self, user_query: str) -> str:
        return f"""请对以下问题进行深度思考和解答：
{user_query}

请务必先输出 <thinking> 标签包裹的思考过程，然后再输出正式回答。
"""

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """执行推理任务"""
        user_query = state.get("user_query", "")
        result = await self._call_llm(self._build_prompt(user_query))

        return {
            **state,
            "final_response": result,
            "agent_responses": state.get("agent_responses", [])
            + [{"agent": "reasoner", "content": result}],
        }

    async def process_stream(self, state: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式执行推理任务"""
        user_query = state.get("user_query", "")
        async for chunk in self._stream_llm(self._build_prompt(user_query)):
            yield chunk
