@echo off
REM CASSIE 本地一键启动（开发模式）
echo [CASSIE] 启动后端 http://localhost:8000 ...
cd /d "%~dp0backend"
start "CASSIE-backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
echo [CASSIE] 启动前端 http://localhost:5173 ...
cd /d "%~dp0frontend"
start "CASSIE-frontend" cmd /k "npm run dev"
echo 两个窗口已启动：后端 8000，前端 5173。
