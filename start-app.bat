@echo off
title AI Restaurant Assistant
cd /d "%~dp0"
start "" cmd /c "timeout /t 5 >nul & start http://127.0.0.1:8000/"
uv run uvicorn app.main:app
pause