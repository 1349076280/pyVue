我将通过添加一个新的技能模块来实现预设提示词功能。

### 1. 创建预设提示词技能文件
创建文件 `backend/app/skills/preset_prompts.py`，其中包含三个基于 LLM 的通用技能：
- **代码审查 (Code Review)**
  - 触发指令：`/review`, `/cr`
  - 功能：作为专家级代码审查员，检查代码的 Bug、安全性与性能问题。
- **中英互译 (Translator)**
  - 触发指令：`/trans`, `/fy`
  - 功能：自动识别语言并进行中英互译，保持信达雅。
- **内容摘要 (Summarizer)**
  - 触发指令：`/sum`, `/zh`
  - 功能：将长文本生成结构清晰的摘要。

每个技能都将封装独立的 System Prompt，并直接调用 LLM 生成结果，不依赖后续的 Writer Agent。

### 2. 注册新技能
修改 `backend/app/graph/workflow.py`：
- 引入 `register_preset_skills`
- 在初始化 `skill_registry` 时调用该注册函数，使新技能生效。

### 3. 验证
- 重启后端服务。
- 在前端输入 `/help` 查看新技能是否出现。
- 尝试输入 `/cr def hello(): print("world")` 等指令验证效果。