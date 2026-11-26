@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
echo SYNTHETIC learning demo. No hardware required. Open http://127.0.0.1:8770/.
".venv\Scripts\python.exe" -B -m Application.Final.dashboard --offline-demo %*
exit /b %errorlevel%
