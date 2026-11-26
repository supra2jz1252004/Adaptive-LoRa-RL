@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup_Environment.ps1 first.
  exit /b 2
)
".venv\Scripts\python.exe" -B -m Application.main mock-demo
exit /b %errorlevel%
