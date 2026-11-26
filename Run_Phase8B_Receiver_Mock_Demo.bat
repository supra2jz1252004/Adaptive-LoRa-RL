@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
echo PHASE 8B STAGE A - MOCK SERIAL ONLY. Keep both ESP32 boards disconnected.
".venv\Scripts\python.exe" -B -m Application.Shadow.receiver_dashboard --mock %*
exit /b %errorlevel%
