@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Existing isolated Python environment missing. See Documentation\Phase8A_Demo_Guide.md
  exit /b 2
)
echo Phase 8A OFFLINE SHADOW - NO RADIO CONTROL. Keep ESP32 boards disconnected.
".venv\Scripts\python.exe" -B -m Application.Shadow.dashboard --console %*
exit /b %errorlevel%
