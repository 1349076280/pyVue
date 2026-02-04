import json
from typing import Any, Dict, Optional, Tuple

import anyio

from app.config import settings


class LangExtractService:
    def __init__(self):
        self._chat_materials: Optional[Tuple[str, list]] = None
        self._doc_materials: Optional[Tuple[str, list]] = None

    def _get_chat_materials(self) -> Tuple[str, list]:
        if self._chat_materials is not None:
            return self._chat_materials

        import langextract as lx

        prompt_description = (
            "从用户消息中抽取结构化信息，用于智能对话编排与后续自动化。\n"
            "要求：\n"
            "1) 抽取必须使用原文片段，不要改写 extraction_text\n"
            "2) 抽取按出现顺序\n"
            "3) 不要抽取重叠片段\n"
            "4) intent 用 attributes.label 表示（仅用以下之一：查询/指令/闲聊/分析/创作）\n"
            "5) entity 用 attributes.type 表示（如：时间/金额/地点/对象/字段/文档/资源）\n"
            "6) constraint 用 attributes.type 表示（如：范围/格式/数量/优先级）\n"
            "7) action 用 attributes.type 表示（如：提取/生成/总结/查询/对比/规划）"
        )

        examples = [
            lx.data.ExampleData(
                text="帮我把 PDF 合同里的金额和日期提取出来，按字段输出。",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="intent",
                        extraction_text="帮我把 PDF 合同里的金额和日期提取出来，按字段输出。",
                        attributes={"label": "字段抽取"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="PDF 合同",
                        attributes={"type": "文档"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="金额",
                        attributes={"type": "字段"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="日期",
                        attributes={"type": "字段"},
                    ),
                    lx.data.Extraction(
                        extraction_class="action",
                        extraction_text="提取",
                        attributes={"type": "提取"},
                    ),
                    lx.data.Extraction(
                        extraction_class="constraint",
                        extraction_text="按字段输出",
                        attributes={"type": "格式"},
                    ),
                ],
            ),
            lx.data.ExampleData(
                text="我今天下午 3 点想预约明天的会议室，预算 500 元以内。",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="intent",
                        extraction_text="我今天下午 3 点想预约明天的会议室，预算 500 元以内。",
                        attributes={"label": "任务规划"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="今天下午 3 点",
                        attributes={"type": "时间"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="明天",
                        attributes={"type": "时间"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="会议室",
                        attributes={"type": "资源"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="预算 500 元以内",
                        attributes={"type": "金额"},
                    ),
                    lx.data.Extraction(
                        extraction_class="action",
                        extraction_text="预约",
                        attributes={"type": "规划"},
                    ),
                    lx.data.Extraction(
                        extraction_class="constraint",
                        extraction_text="500 元以内",
                        attributes={"type": "范围"},
                    ),
                ],
            ),
        ]

        self._chat_materials = (prompt_description, examples)
        return self._chat_materials

    def _get_doc_materials(self) -> Tuple[str, list]:
        if self._doc_materials is not None:
            return self._doc_materials

        import langextract as lx

        prompt_description = (
            "从文档内容中抽取用于检索增强的标签。\n"
            "要求：\n"
            "1) 只抽取原文中出现过的关键词/实体，不要改写 extraction_text\n"
            "2) keyword 表示可用于检索的关键词（attributes.type 可选：主题/术语/对象）\n"
            "3) entity 表示重要实体（attributes.type 可选：人/组织/地点/产品/时间/金额）\n"
            "4) 每类最多 8 个"
        )

        examples = [
            lx.data.ExampleData(
                text="本合同约定：甲方在 2025 年 1 月 1 日前支付 5000 元服务费，服务周期为 12 个月。",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="keyword",
                        extraction_text="合同",
                        attributes={"type": "主题"},
                    ),
                    lx.data.Extraction(
                        extraction_class="keyword",
                        extraction_text="服务费",
                        attributes={"type": "术语"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="2025 年 1 月 1 日",
                        attributes={"type": "时间"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="5000 元",
                        attributes={"type": "金额"},
                    ),
                    lx.data.Extraction(
                        extraction_class="entity",
                        extraction_text="12 个月",
                        attributes={"type": "时间"},
                    ),
                ],
            )
        ]

        self._doc_materials = (prompt_description, examples)
        return self._doc_materials

    def _call_langextract(self, text: str, prompt_description: str, examples: list):
        import langextract as lx

        model_url = settings.OPENAI_BASE_URL or None
        return lx.extract(
            text_or_documents=text,
            prompt_description=prompt_description,
            examples=examples,
            model_id=settings.MODEL_NAME or "gpt-3.5-turbo",
            api_key=settings.OPENAI_API_KEY or None,
            model_url=model_url,
            show_progress=False,
            max_workers=1,
            batch_length=1,
            max_char_buffer=900,
            temperature=0.0,
            use_schema_constraints=False,
        )

    def _serialize_result(self, doc) -> Dict[str, Any]:
        items = []
        intent_label = None
        action_types = []

        for e in getattr(doc, "extractions", []) or []:
            start = None
            end = None
            if getattr(e, "char_interval", None) is not None:
                start = getattr(e.char_interval, "start_pos", None)
                end = getattr(e.char_interval, "end_pos", None)

            attributes = getattr(e, "attributes", None) or {}
            if getattr(e, "extraction_class", None) == "intent":
                label = attributes.get("label")
                if isinstance(label, str) and label:
                    intent_label = label
            if getattr(e, "extraction_class", None) == "action":
                t = attributes.get("type")
                if isinstance(t, str) and t:
                    action_types.append(t)

            items.append(
                {
                    "class": getattr(e, "extraction_class", ""),
                    "text": getattr(e, "extraction_text", ""),
                    "start": start,
                    "end": end,
                    "attributes": attributes,
                }
            )

        def _normalize_intent(label: str) -> str:
            l = (label or "").strip().lower()
            mapping = {
                "查询": "查询",
                "指令": "指令",
                "闲聊": "闲聊",
                "分析": "分析",
                "创作": "创作",
                "问题解答": "查询",
                "知识库检索": "查询",
                "字段抽取": "指令",
                "任务规划": "指令",
                "知识入库": "指令",
                "chat": "闲聊",
                "query": "查询",
                "command": "指令",
                "analysis": "分析",
                "creation": "创作",
            }
            if label in mapping:
                return mapping[label]
            return mapping.get(l, "")

        if intent_label:
            intent_label = _normalize_intent(intent_label)
        if not intent_label:
            for t in action_types:
                if t in ("查询", "检索"):
                    intent_label = "查询"
                    break
                if t in ("提取", "抽取", "预约", "规划", "对比"):
                    intent_label = "指令"
                    break
                if t in ("生成", "创作", "写"):
                    intent_label = "创作"
                    break
                if t in ("总结", "分析"):
                    intent_label = "分析"
                    break
            intent_label = intent_label or None

        return {
            "intent": intent_label,
            "items": items,
        }

    def _render_html(self, user_text: str, payload: Dict[str, Any]) -> str:
        intent = payload.get("intent") or "未识别"
        if isinstance(intent, str) and intent:
            intent = (
                intent.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
                .replace("'", "&#39;")
            )
        items = payload.get("items", []) or []

        entities = [i for i in items if i.get("class") == "entity"]
        actions = [i for i in items if i.get("class") == "action"]
        constraints = [i for i in items if i.get("class") == "constraint"]

        def _li(item: dict) -> str:
            text = item.get("text", "")
            t = ""
            attrs = item.get("attributes") or {}
            if isinstance(attrs, dict) and attrs.get("type"):
                t = str(attrs.get("type"))
            if t:
                return f'<li><span class="keyword">{t}</span> {text}</li>'
            return f"<li>{text}</li>"

        parts = [
            '<h4 class="section-title">🧩 结构化抽取</h4>',
            f'<p><span class="highlight">意图</span>：{intent}</p>',
            '<hr class="divider">',
            '<h4 class="section-title">📌 关键信息</h4>',
            "<p>以下内容用于辅助路由、参数补全、知识库入库与检索。</p>",
        ]

        if entities:
            parts.append('<p><span class="highlight">实体</span></p>')
            parts.append('<ul class="styled-list">')
            parts.extend([_li(i) for i in entities])
            parts.append("</ul>")

        if actions:
            parts.append('<p><span class="highlight">动作</span></p>')
            parts.append('<ul class="styled-list">')
            parts.extend([_li(i) for i in actions])
            parts.append("</ul>")

        if constraints:
            parts.append('<p><span class="highlight">约束</span></p>')
            parts.append('<ul class="styled-list">')
            parts.extend([_li(i) for i in constraints])
            parts.append("</ul>")

        if not (entities or actions or constraints):
            parts.append(
                '<div class="tip-box">💡 未抽取到明确的实体/动作/约束，可继续追问补充参数。</div>'
            )

        parts.append("<details>")
        parts.append("<summary>查看原始抽取结果</summary>")
        parts.append(
            f'<pre class="code-block"><code>{json.dumps(payload, ensure_ascii=False, indent=2)}</code></pre>'
        )
        parts.append("</details>")

        return "".join(parts)

    async def extract_chat_html(
        self, user_text: str, fallback_intent: str = ""
    ) -> Dict[str, Any]:
        if not (settings.OPENAI_API_KEY and settings.MODEL_NAME):
            payload = {"intent": (fallback_intent or None), "items": []}
            return {"payload": payload, "html": self._render_html(user_text, payload)}

        prompt_description, examples = self._get_chat_materials()

        def _run():
            doc = self._call_langextract(user_text, prompt_description, examples)
            payload = self._serialize_result(doc)
            if not payload.get("intent") and fallback_intent:
                payload["intent"] = fallback_intent
            return {"payload": payload, "html": self._render_html(user_text, payload)}

        try:
            return await anyio.to_thread.run_sync(_run)
        except Exception:
            payload = {"intent": (fallback_intent or None), "items": []}
            return {"payload": payload, "html": self._render_html(user_text, payload)}

    def extract_document_tags(self, text: str) -> Dict[str, str]:
        if not (settings.OPENAI_API_KEY and settings.MODEL_NAME):
            return {"keywords": "", "entities": ""}

        prompt_description, examples = self._get_doc_materials()
        snippet = (text or "")[:1500]

        try:
            doc = self._call_langextract(snippet, prompt_description, examples)
            payload = self._serialize_result(doc)
            keywords = []
            entities = []
            for item in payload.get("items", []) or []:
                if item.get("class") == "keyword":
                    keywords.append(item.get("text", ""))
                if item.get("class") == "entity":
                    entities.append(item.get("text", ""))

            keywords = [k for k in keywords if k]
            entities = [e for e in entities if e]

            return {
                "keywords": "，".join(dict.fromkeys(keywords)),
                "entities": "，".join(dict.fromkeys(entities)),
            }
        except Exception:
            return {"keywords": "", "entities": ""}


langextract_service = LangExtractService()
