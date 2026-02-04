---
alwaysApply: false
---
# 项目规则（精简版）

1. 结构：`backend/app`（agents、graph、rag、config.py、main.py），`frontend/src`（components/ChatInterface.vue、App.vue、main.ts）。依赖：`backend/pyproject.toml`、`frontend/package.json`。
2. 技术：后端 Python 3.10+ FastAPI；LangChain/LangGraph；ChromaDB；conda 环境；uv 管理依赖。前端 Vue3 + TS + Vite，HTTP 用 Axios，状态按需 Pinia。
3. Python：遵循 PEP8；函数/类写类型注解与 docstring；命名 `snake_case`/`PascalCase`/`UPPER_SNAKE_CASE`。
4. Vue：Composition API；ref/reactive；组件文件名 PascalCase；样式 scoped。
5. 环境变量：必填 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`MODEL_NAME`、`HOST`、`PORT`；可选 `TEMPERATURE`、`MAX_TOKENS`、`ENABLE_RAG`、`ENABLE_DEEP_THINKING`。
6. 依赖：只维护 `pyproject.toml` 与 `package.json`；不提交 `requirements.txt`；虚拟环境目录不入库。
7. API：路由统一 `/api/...`；建议返回 `{success,data,message}`；错误用标准 HTTP 状态码并保持统一格式。
8. 智能体/工作流：智能体继承 BaseAgent，实现 `process`/`process_stream`；工作流用 LangGraph，状态可追踪，支持分支与流式。
9. RAG：支持 txt/md/pdf/docx；分块约 `chunk_size=500`、`overlap=50`；相似度阈值 0.5；默认 `k=4`。
10. 测试：pytest；覆盖关键逻辑与接口；外部依赖用 mock。
11. Git：分支 `main/develop/feature/*/hotfix/*`；提交类型用 `feat/fix/refactor/test/chore` 等。
