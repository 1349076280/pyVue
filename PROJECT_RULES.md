# 项目开发规范

## 1. 项目结构

```
pyVue/
├── backend/                 # Python 后端
│   ├── app/
│   │   ├── agents/         # 智能体模块
│   │   ├── graph/          # 工作流模块
│   │   ├── rag/            # RAG 模块
│   │   ├── config.py       # 配置管理
│   │   └── main.py         # 主应用
│   ├── .env               # 环境变量
│   └── pyproject.toml     # 依赖管理
├── frontend/               # Vue 前端
│   ├── src/
│   │   ├── components/
│   │   │   └── ChatInterface.vue
│   │   ├── App.vue
│   │   └── main.js
│   └── package.json
└── docs/                   # 文档
```

## 2. 技术栈规范

### 2.1 后端技术栈

- **Python**: 3.10+
- **框架**: FastAPI
- **AI 框架**: LangChain + LangGraph
- **向量库**: ChromaDB
- **依赖管理**: uv + pyproject.toml
- **虚拟环境**: conda

### 2.2 前端技术栈

- **框架**: Vue 3 + TypeScript
- **构建工具**: Vite
- **状态管理**: Pinia (如需要)
- **HTTP 客户端**: Axios

## 3. 代码规范

### 3.1 Python 代码规范

- **代码风格**: PEP 8
- **命名规范**:
  - 变量/函数: `snake_case`
  - 类名: `PascalCase`
  - 常量: `UPPER_SNAKE_CASE`
- **类型注解**: 所有函数必须有类型注解
- **文档字符串**: 所有公共函数和类必须有文档字符串

### 3.2 Vue 代码规范

- **组件命名**: `PascalCase` (文件名) 或 `kebab-case`
- **模板**: 使用 Composition API
- **样式**: 使用 scoped CSS 或 CSS Modules
- **响应式**: 使用 ref/reactive

## 4. 项目配置

### 4.1 环境变量

```bash
# .env
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=deepseek-reasoner
TEMPERATURE=0.7
MAX_TOKENS=512
ENABLE_RAG=true
ENABLE_DEEP_THINKING=true
HOST=0.0.0.0
PORT=8000
```

### 4.2 依赖管理

- 使用 `pyproject.toml` 管理 Python 依赖
- 使用 `package.json` 管理前端依赖
- 不提交 `requirements.txt`

## 5. Git 工作流

### 5.1 分支策略

- `main`: 生产环境代码
- `develop`: 开发环境代码
- `feature/*`: 功能分支
- `hotfix/*`: 紧急修复分支

### 5.2 提交规范

```
<type>(<scope>): <subject>

<body>

<footer>
```

**type 类型**:

- `feat`: 新功能
- `fix`: 修复 bug
- `docs`: 文档更新
- `style`: 代码格式调整
- `refactor`: 重构
- `test`: 测试相关
- `chore`: 构建过程或辅助工具的变动

## 6. API 设计规范

### 6.1 路由命名

- 使用名词复数形式
- 使用 kebab-case
- 示例: `/api/chat/messages`, `/api/knowledge/documents`

### 6.2 响应格式

```json
{
  "success": true,
  "data": {},
  "message": "操作成功",
  "timestamp": "2025-01-01T00:00:00Z"
}
```

### 6.3 错误处理

- 使用标准 HTTP 状态码
- 统一错误响应格式

## 7. 智能体开发规范

### 7.1 智能体设计

- 继承 `BaseAgent` 抽象类
- 实现 `process` 和 `process_stream` 方法
- 使用配置参数控制行为

### 7.2 工作流设计

- 使用 LangGraph 定义状态和节点
- 支持条件分支和并行处理
- 保持状态可追踪

## 8. RAG 系统规范

### 8.1 文档处理

- 支持格式: `.txt`, `.md`, `.pdf`, `.docx`
- 文档分块策略: 递归字符分割
- 向量维度: 384 (默认)

### 8.2 检索策略

- 相似度阈值: 0.5
- 返回结果数: 4
- 支持 MMR 重排序

## 9. 前端界面规范

### 9.1 组件结构

- 单一职责原则
- 可复用性设计
- 类型安全

### 9.2 状态管理

- 会话状态本地管理
- 配置状态全局管理
- 错误状态统一处理

## 10. 测试规范

### 10.1 单元测试

- 覆盖率: >80%
- 使用 pytest
- Mock 外部依赖

### 10.2 集成测试

- API 端点测试
- 工作流测试
- RAG 功能测试

## 11. 部署规范

### 11.1 环境准备

- Conda 虚拟环境
- uv 依赖管理
- 环境变量配置

### 11.2 部署脚本

- 自动化部署脚本
- 健康检查
- 日志管理

## 12. 性能优化

### 12.1 后端优化

- 模型参数调优
- 缓存策略
- 异步处理

### 12.2 前端优化

- 组件懒加载
- 虚拟滚动
- SSE 流式输出

## 13. 安全规范

### 13.1 API 安全

- API 密钥管理
- 请求频率限制
- 输入验证

### 13.2 数据安全

- 敏感信息加密
- 数据访问控制
- 审计日志

## 14. 文档规范

### 14.1 代码注释

- 函数/类文档字符串
- 复杂逻辑注释
- API 接口文档

### 14.2 项目文档

- README.md
- API 文档
- 部署指南
- 用户手册

## 15. 代码审查清单

- [ ] 代码符合规范
- [ ] 单元测试通过
- [ ] 文档完整
- [ ] 安全检查通过
- [ ] 性能测试通过
- [ ] 无硬编码值
- [ ] 错误处理完善
- [ ] 日志记录适当
