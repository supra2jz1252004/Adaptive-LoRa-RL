@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
".venv\Scripts\python.exe" -B -m Application.Learning.demo --training-summary %*
exit /b %errorlevel%
