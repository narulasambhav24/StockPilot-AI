@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
if not exist .venv\ready (
 .venv\Scripts\python -m pip install -r requirements.txt
 if errorlevel 1 goto fail
 echo installed>.venv\ready
)
if not exist store.db .venv\Scripts\python init.py
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8000 and use your private .env credentials
.venv\Scripts\python -m uvicorn backend.app:app --port 8000
:fail
pause
