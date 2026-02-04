@echo off
chcp 65001 >nul
echo ========================================
echo   多智能体对话系统 - 启动
echo ========================================
echo.

REM 激活 conda 环境
call conda activate multi-agent-chat

REM 启动后端服务
echo [后端] 启动 FastAPI 服务 (端口 8000)...
start "Backend Server" cmd /k "cd backend && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

REM 等待后端启动
timeout /t 3 /nobreak >nul

REM 安装前端依赖并启动
echo [前端] 启动 Vue 开发服务器 (端口 3000)...
cd frontend
if not exist node_modules (
    echo [前端] 首次运行，安装依赖...
    call npm install
)
start "Frontend Server" cmd /k "npm run dev"

echo.
echo ========================================
echo   服务已启动！
echo ========================================
echo.
echo   前端地址: http://localhost:3000
echo   后端API: http://localhost:8000
echo   API文档: http://localhost:8000/docs
echo.
echo   关闭此窗口不会停止服务
echo   要停止服务，请关闭 Backend Server 和 Frontend Server 窗口
echo.
pause
