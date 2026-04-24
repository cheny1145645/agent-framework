@echo off
chcp 65001 >nul 2>&1
title OmniAgent 一键启动

echo.
echo  ========================================
echo     OmniAgent 一键启动
echo  ========================================
echo.

::: ========== 检测环境 ==========

::: 检测 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.9+
    pause
    exit /b 1
)
echo       Python: OK

::: 检测是否有前端 package.json (Vite 模式)
if exist "%~dp0frontend\package.json" (
    :: 有 package.json，检测 Node
    node --version >nul 2>&1
    if errorlevel 1 (
        echo [警告] 前端目录有 package.json 但未找到 Node.js，无法启动前端
        set FRONTEND_MODE=none
    ) else (
        echo       Node.js: OK
        set FRONTEND_MODE=vite
    )
) else (
    :: 没有 package.json，检查是否有 dist 目录
    if exist "%~dp0frontend\dist" (
        echo [提示] 前端无 package.json 但有 dist 目录，将使用静态服务器模式
        set FRONTEND_MODE=static
    ) else (
        echo [错误] 前端无 package.json 且无 dist 目录，请先运行 npm run build
        pause
        exit /b 1
    )
)

::: ========== 检测 Ollama ==========
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo [提示] Ollama 未运行，如需本地模型请单独启动: ollama serve
    echo.
)

::: ========== 启动后端 ==========
echo.
echo [1/2] 启动后端服务...
cd /d "%~dp0backend"
start "OmniAgent-Backend" cmd /k "title OmniAgent-Backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

::: 等待后端启动
echo       等待后端就绪...
timeout /t 4 /nobreak >nul

::: 检查后端健康状态
curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo [警告] 后端可能未完全启动，请检查后端窗口
) else (
    echo       后端已就绪
)

::: ========== 启动前端 ==========
echo.
echo [2/2] 启动前端服务...

if "%FRONTEND_MODE%"=="vite" (
    :: Vite 开发模式（需要 npm run dev，会热重载）
    cd /d "%~dp0frontend"
    start "OmniAgent-Frontend" cmd /k "title OmniAgent-Frontend && npm run dev"
    echo       使用 Vite 开发服务器 (http://localhost:3000)
) else if "%FRONTEND_MODE%"=="static" (
    :: 静态 SPA 模式（生产构建，使用 npx serve 支持 SPA 路由）
    cd /d "%~dp0frontend"
    start "OmniAgent-Frontend" cmd /k "title OmniAgent-Frontend && npx serve dist -p 5173 -s"
    echo       使用静态服务器模式 (http://localhost:5173)
) else (
    echo       前端未启动（请检查 Node.js 是否安装）
)

echo.
echo  ========================================
echo      启动完成！
echo.
echo      前端界面:  http://localhost:3000   ^(Vite dev^)
echo              或 http://localhost:5173   ^(静态模式^)
echo      后端 API:  http://localhost:8000
echo      API 文档:  http://localhost:8000/docs
echo.
echo      请按 Enter 打开浏览器...
echo  ========================================
echo.
pause >nul

::: 打开浏览器（优先 3000 dev 端口）
start http://localhost:3000
