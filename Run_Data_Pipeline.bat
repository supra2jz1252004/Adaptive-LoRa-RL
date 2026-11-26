@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup_Environment.ps1 first. No hardware connection is needed.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m Application.Data_Pipeline.pipeline
pause
