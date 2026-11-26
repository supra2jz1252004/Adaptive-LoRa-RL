@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
echo Default: OBSERVE ONLY. No serial port is opened without explicit approval and qualification files.
echo Open http://127.0.0.1:8770/ after the server starts. Ctrl+C stops.
".venv\Scripts\python.exe" -B -m Application.Final.dashboard %*
exit /b %errorlevel%
