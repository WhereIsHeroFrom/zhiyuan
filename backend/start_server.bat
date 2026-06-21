@echo off
chcp 65001 > nul
cd /d "%~dp0"
venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
