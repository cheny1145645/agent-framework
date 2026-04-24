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

REM === 查找可用 Python ===
set PY=
for %%p in ("D:\ai\1\python.exe" "D:\000\python.exe" "C:\Users\27567\AppData\Local\Programs\Python\Python39\python.exe" python python3) do (
    if not defined PY (
        %%~fp --version >nul 2>&1
        if !errorlevel! equ 0 (
            set "PY=%%~fp"
            echo [OK] Python: %%~fp
        )
    )
)

if not defined PY (
    echo [ERROR] 未找到 Python 3.9+，请先安装
    pause
    exit /b 1
)

%PY% --version

REM === 重建虚拟环境 ===
echo.
echo [INFO] 重建虚拟环境...
if exist "venv" rmdir /s /q venv
%PY% -m venv venv

REM === 安装依赖 ===
echo.
echo [INFO] 安装依赖（清华镜像，仅二进制包）...
call venv\Scripts\pip install --quiet -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --only-binary=:all:
if errorlevel 1 (
    echo [WARN] 安装有警告，继续...
)

REM === 验证后端能启动 ===
echo.
echo [INFO] 验证后端导入...
call venv\Scripts\python -c "from app.main import app; print('[OK] backend import OK')"
if errorlevel 1 (
    echo [ERROR] 后端导入失败
    pause
    exit /b 1
)

REM === 启动后端 ===
echo.
echo [INFO] 启动后端...
start "OmniAgent-Backend" cmd /k "title OmniAgent-Backend && cd /d %ROOT% && venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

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
