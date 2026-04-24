@echo off
chcp 65001 >nul 2>&1
title OmniAgent 停止

echo.
echo  ========================================
echo     OmniAgent 停止
echo  ========================================
echo.

::: 杀掉后端 (uvicorn 进程)
echo [1/3] 停止后端服务...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    echo       终止进程 %%a...
    taskkill /F /PID %%a >nul 2>&1
)

::: 杀掉前端 Vite dev (端口 3000)
echo [2/3] 停止前端服务 (Vite dev :3000)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :3000 ^| findstr LISTENING') do (
    echo       终止进程 %%a...
    taskkill /F /PID %%a >nul 2>&1
)

::: 杀掉前端静态模式 (端口 5173)
echo [3/3] 停止前端服务 (静态 :5173)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5173 ^| findstr LISTENING') do (
    echo       终止进程 %%a...
    taskkill /F /PID %%a >nul 2>&1
)

::: 也尝试按窗口名关闭
taskkill /F /IM cmd.exe /FI "WINDOWTITLE eq OmniAgent-Backend*" >nul 2>&1
taskkill /F /IM cmd.exe /FI "WINDOWTITLE eq OmniAgent-Frontend*" >nul 2>&1

echo.
echo  ========================================
echo      服务已停止
echo ========================================
echo.
pause
