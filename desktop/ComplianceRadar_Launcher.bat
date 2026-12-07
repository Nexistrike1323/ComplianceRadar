@echo off
title ComplianceRadar Launcher
cd /d "%~dp0\.."
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Python 3.11+ is required. Please install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)
python desktop\launcher.py
pause
