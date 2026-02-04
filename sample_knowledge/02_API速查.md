# API 速查（用于知识库检索）

代号：KG-DEMO-API-002

本文件提供接口速查与示例，适合测试“问接口 -> 检索命中 -> 答案引用”的效果。

## 1. 常用接口
- `POST /api/chat/stream`：SSE 流式聊天（核心）
- `POST /api/chat`：非流式聊天
- `POST /api/intent`：意图识别（返回：查询/指令/闲聊/分析/创作/未识别）
- `GET /api/skills`：技能列表
- `GET /api/agents`：智能体列表

## 2. `/api/chat/stream`（SSE）事件格式
每个事件块：
- `event: <event_type>`
- `data: <json>`
- 以空行结尾

事件类型：
- `agent_start`：`{"agent":"writer","message":"..."}`（message 可选）
- `agent_chunk`：`{"agent":"writer","chunk":"..."}`（chunk 是增量内容）
- `agent_end`：`{"agent":"writer"}`（payload 可选）
- `workflow_end`：`{"message":"complete"}` 或 `{"message":"guided","payload":{...}}`

关键词：KG-DEMO-SSE-003

## 3. 引导模式（guided）
当系统判断“需要补充需求信息”时会进入 guided：
- 后端发送 `workflow_end`，`message="guided"`，并携带 `payload`：
  - `prompt`：中文提示语
  - `options`：多个可选项（id/label/collected_patch）
  - `defaults`：跳过引导时的默认补全信息

前端表现：
- 引导提示以“聊天消息”形式展示，用户点击选项继续下一轮。

## 4. 建议检索测试问法
- “/api/chat/stream 的事件有哪些？分别是什么结构？”
- “进入 guided 的条件是什么？”
- “KG-DEMO-API-002 是什么？”

