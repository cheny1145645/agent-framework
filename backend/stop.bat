@echo off
chcp 65001 >nul
echo ========================================
echo   OmniAgent 停止脚本
echo ========================================
echo.

REM 查找并终止 OmniAgent 进程
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    echo [INFO] 终止进程 PID: %%a
    taskkill /PID %%a /F >nul 2>&1
)

REM 关闭 Node 端口占用（如有）
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5173 ^| findstr LISTENING') do (
    echo [INFO] 终止前端进程 PID: %%a
    taskkill /PID %%a /F >nul 2>&1
)

echo [OK] OmniAgent 已停止
pause
