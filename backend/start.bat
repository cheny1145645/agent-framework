@echo off
chcp 65001 >nul
cls
setlocal enabledelayedexpansion
echo ========================================
echo   OmniAgent 一键启动
echo ========================================
echo.

set ROOT=%~dp0
cd /d "%ROOT%"

REM === 检查 venv ===
if not exist "venv\Scripts\python.exe" (
    echo [INFO] 创建虚拟环境...
    C:\Users\27567\AppData\Local\Programs\Python\Python39\python.exe -m venv --copies venv
    C:\Users\27567\AppData\Local\Programs\Python\Python39\python.exe -m pip install --target=venv\Lib\site-packages -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --only-binary=:all:
    if errorlevel 1 (
        echo [WARN] 安装有瑕疵警告，继续...
    )
)

REM === 强制 Python39 在 PATH 最前面（防止 D:\ai\1 等损坏环境干扰子进程）===
set "PATH=%ROOT%venv\Scripts;%PATH%"

REM === 验证 Python ===
python --version
echo.

REM === 验证后端导入 ===
echo [INFO] 验证后端导入...
python -c "from app.main import app; print('[OK] backend import OK')"
if errorlevel 1 (
    echo [ERROR] 后端导入失败
    pause
    exit /b 1
)

REM === 启动后端（带热重载）===
echo [INFO] 启动后端...
start "OmniAgent-Backend" cmd /k "title OmniAgent-Backend && set "PATH=%ROOT%venv\Scripts;%%PATH%%" && cd /d %ROOT% && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

REM === 启动前端 ===
if exist "..\frontend\package.json" (
    echo [INFO] 启动前端...
    start "OmniAgent-Frontend" cmd /k "title OmniAgent-Frontend && cd /d %ROOT%..\frontend && npm run dev"
) else (
    echo [WARN] 未找到前端目录
)

echo.
echo ========================================
echo   启动完成
echo   后端: http://localhost:8000
echo   前端: http://localhost:5173
echo ========================================
start http://localhost:8000
endlocal
