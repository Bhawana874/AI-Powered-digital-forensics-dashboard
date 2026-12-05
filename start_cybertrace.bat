@echo off
title CYBERTRACE AI - Launcher
set ROOT=%~dp0

echo ========================================================
echo   CYBERTRACE AI - Intelligent Digital Forensics Suite
echo   From Digital Evidence to Forensic Intelligence.
echo ========================================================
echo.

echo [1/3] Initializing SQLite database...
"%ROOT%backend\.venv\Scripts\python.exe" "%ROOT%scripts\init_db.py"

echo [2/3] Starting FastAPI Backend on http://localhost:8000 ...
start "CyberTrace AI Backend" cmd /k "cd /d %ROOT%backend && "%ROOT%backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo [3/3] Starting React Frontend on http://localhost:5173 ...
start "CyberTrace AI Frontend" cmd /k "cd /d %ROOT%frontend && npm.cmd run dev -- --host 127.0.0.1 --port 5173"

timeout /t 4 /nobreak >nul
start "" http://localhost:5173

echo.
echo Services launched:
echo   Frontend : http://localhost:5173
echo   Backend  : http://localhost:8000
echo   API Docs : http://localhost:8000/docs
echo.
pause
