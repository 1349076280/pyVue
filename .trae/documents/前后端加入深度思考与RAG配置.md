# 添加前后端配置以控制深度思考和RAG

本计划旨在为前后端添加配置选项，允许用户控制模型是否进行"深度思考"（Deep Thinking）以及是否使用"检索增强生成"（RAG）。

## 后端修改

### 1. 修改 `backend/app/graph/workflow.py`
- **更新 `AgentState`**:
  - 添加 `deep_thinking` (bool) 字段。
  - 添加 `use_rag` (bool) 字段。
- **更新 `run_multi_agent_chat_stream`**:
  - 函数签名增加 `deep_thinking` 和 `use_rag` 参数。
  - 在初始化 `state` 时传入这两个参数。
  - **逻辑调整**:
    - **RAG 控制**: 在检查 `has_relevant_documents` 之前，先检查 `state["use_rag"]`。如果为 `False`，则直接跳过 RAG 步骤。
    - **深度思考控制**: 
      - 如果 `state["deep_thinking"]` 为 `False`，强制 `is_complex` 为 `False`，直接跳过研究员和分析师步骤，由协调员直接交给撰稿人（快速输出）。
      - 如果 `state["deep_thinking"]` 为 `True`，则允许进入复杂处理流程（或者强制进入，取决于您的具体需求，通常意味着允许模型进行更深度的推理）。我们将实现为：如果开启深度思考，则倾向于使用研究员/分析师；如果关闭，则跳过。

### 2. 修改 `backend/app/main.py`
- **更新 `/api/chat/stream` 接口**:
  - 增加查询参数 `deep_thinking: bool` (默认 True) 和 `use_rag: bool` (默认 True)。
  - 将这些参数传递给 `run_multi_agent_chat_stream`。

## 前端修改

### 3. 修改 `frontend/src/components/ChatInterface.vue`
- **添加状态变量**:
  - `enableDeepThinking` (默认 true)
  - `enableRag` (默认 true)
- **添加 UI 控件**:
  - 在聊天输入框上方或控制面板中添加两个开关/复选框：
    - "🧠 深度思考" (Deep Thinking)
    - "📚 使用知识库" (Use RAG)
- **更新发送逻辑**:
  - 在 `sendMessage` 函数中，构建 SSE 请求 URL 时，将 `deep_thinking` 和 `use_rag` 作为查询参数附加到 URL 中。

## 验证计划
1. **RAG 开关测试**:
   - 上传文档。
   - 关闭 "使用知识库" -> 提问文档相关问题 -> 确认模型不使用知识库信息。
   - 开启 "使用知识库" -> 提问文档相关问题 -> 确认模型使用知识库信息。
2. **深度思考开关测试**:
   - 关闭 "深度思考" -> 提问复杂问题 -> 确认模型跳过研究员/分析师步骤，快速返回。
   - 开启 "深度思考" -> 提问复杂问题 -> 确认模型触发完整的工作流（研究员 -> 分析师 -> 撰稿人）。
