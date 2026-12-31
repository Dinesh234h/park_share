@echo off
cd /d "%~dp0"
echo ParkShare development demo - no real payments
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 from python.org, then run this file again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 (pause & exit /b 1)
cd backend
"..\.venv\Scripts\python.exe" -m scripts.seed_demo
if errorlevel 1 (pause & exit /b 1)
echo Background booking maintenance starts automatically with the API.
start "" http://127.0.0.1:8000
"..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
