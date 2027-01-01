@echo off
cd /d "%~dp0"
echo ParkShare - connect Razorpay Test Mode
echo Stop any running ParkShare server before changing payment settings.
if not exist ".venv\Scripts\python.exe" (
  echo Run START_WINDOWS.bat once first to install the dependencies, then stop the server.
  pause
  exit /b 1
)
cd backend
"..\.venv\Scripts\python.exe" -m scripts.configure_test_payments
if errorlevel 1 (pause & exit /b 1)
echo.
echo Start ParkShare again with START_WINDOWS.bat.
pause
