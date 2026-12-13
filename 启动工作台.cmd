@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist "runtime\python\python.exe" (
    "runtime\python\python.exe" -s -X utf8 deploy.py %*
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -X utf8 deploy.py %*
) else (
    py -3.12 -X utf8 deploy.py %*
)
if errorlevel 1 (
    echo 启动未完成。源码版需要 Python 3.12，预构建 ZIP 自带运行环境。
    pause
    exit /b 1
)

