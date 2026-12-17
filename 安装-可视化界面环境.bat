@echo off
title autowzry - install GUI environment
cd /d "%~dp0"

echo ============================================================
echo   autowzry : install GUI environment (Python 3.13 + PySide6)
echo ============================================================
echo.

echo [1/3] creating .gui-venv ...
py -3.13 -m venv .gui-venv
if errorlevel 1 (
    echo.
    echo [ERROR] Python 3.13 not found. Please install Python 3.13 first.
    pause
    exit /b 1
)

echo [2/3] upgrading pip ...
".gui-venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple --upgrade pip
if errorlevel 1 (
    echo.
    echo [ERROR] pip upgrade failed.
    pause
    exit /b 1
)

echo [3/3] installing PySide6 + psutil ...
".gui-venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r "gui\requirements.txt"
if errorlevel 1 (
    echo.
    echo [ERROR] pip install failed.
    pause
    exit /b 1
)

echo.
echo Done. You can now double-click "启动-可视化界面.bat".
echo.
pause
