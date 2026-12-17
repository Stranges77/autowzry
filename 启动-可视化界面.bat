@echo off
title autowzry - GUI
cd /d "%~dp0"
set "GUI_PY=%~dp0.gui-venv\Scripts\python.exe"
set "GUI_PYW=%~dp0.gui-venv\Scripts\pythonw.exe"
set "GUI_MAIN=%~dp0gui\main.py"

if not exist "%GUI_PYW%" (
    echo ============================================================
    echo   [ERROR] GUI environment not found: .gui-venv
    echo.
    echo   Please run the GUI install bat in this folder once, then retry.
    echo ============================================================
    pause
    exit /b 1
)

"%GUI_PY%" -c "import PySide6; import gui.main" >nul 2>&1
if errorlevel 1 (
    echo ============================================================
    echo   [ERROR] GUI dependencies are broken.
    echo   Please run the GUI install bat in this folder again.
    echo ============================================================
    "%GUI_PY%" -c "import PySide6; import gui.main"
    pause
    exit /b 1
)

start "" "%GUI_PYW%" "%GUI_MAIN%"
exit /b 0
