@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
set PYTHONUTF8=1
echo PHASE 8B - RECORDED RECEIVER SERIAL CAPTURE - OFFLINE REPLAY.
echo No ESP32 is required. No COM port is opened. Previous hardware approval is consumed.
".venv\Scripts\python.exe" -B -m Application.Shadow.receiver_dashboard --recorded %*
exit /b %errorlevel%
