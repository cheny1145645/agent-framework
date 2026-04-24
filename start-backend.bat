@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo OmniAgent 后端启动器
echo ========================================
echo.

:: 1. 杀掉占用了 8000 端口的进程
echo [1/4] 检查端口 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    echo     发现进程 %%a，正在终止...
    taskkill /F /PID %%a >nul 2>&1
)
echo     端口已释放
echo.

:: 2. 检查 Python
echo [2/4] 检查 Python 环境...
where python >nul 2>&1
if %errorlevel% neq 0 (
    where D:\ai\1\python.exe >nul 2>&1
    if %errorlevel% neq 0 (
        echo     错误：找不到 Python
        pause
        exit /b 1
    )
    set PY=D:\ai\1\python.exe
) else (
    set PY=python
)
echo     使用: %PY%
echo.

:: 3. 检查后端目录
echo [3/4] 检查后端目录...
if not exist "E:\agent-framework\backend\app\main.py" (
    echo     错误：找不到 E:\agent-framework\backend\app\main.py
    pause
    exit /b 1
)
echo     后端目录正常
echo.

:: 4. 启动后端
echo [4/4] 启动 uvicorn...
echo.
echo     访问 http://localhost:8000
echo     按 Ctrl+C 停止
echo.
cd /d E:\agent-framework\backend
%PY% -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir E:\agent-framework\backend
