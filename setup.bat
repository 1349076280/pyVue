@echo off
chcp 65001 >nul
echo ========================================
echo   多智能体对话系统 - 环境初始化
echo ========================================
echo.

REM 检查 conda 是否可用
where conda >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 conda，请先安装 Anaconda 或 Miniconda
    pause
    exit /b 1
)

REM 创建 conda 环境
echo [1/4] 创建 conda 虚拟环境 (multi-agent-chat)...
call conda create -n multi-agent-chat python=3.11 -y
if %errorlevel% neq 0 (
    echo [错误] conda 环境创建失败
    pause
    exit /b 1
)

REM 激活环境
echo [2/4] 激活 conda 环境...
call conda activate multi-agent-chat

REM 安装 uv
echo [3/4] 安装 uv 包管理器...
pip install uv -q

REM 使用 uv 安装依赖
echo [4/4] 使用 uv 安装项目依赖...
cd backend
uv pip install -e .

echo.
echo ========================================
echo   环境初始化完成！
echo ========================================
echo.
echo 下一步：
echo   1. 复制 backend\.env.example 为 backend\.env
echo   2. 在 .env 中配置您的 OPENAI_API_KEY
echo   3. 运行 start.bat 启动项目
echo.
pause
