@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Project Python environment is missing.
  exit /b 2
)
if /I "%~1"=="--rx-only" (
  ".venv\Scripts\python.exe" -B -m Application.Final.portable_live %*
) else (
  ".venv\Scripts\python.exe" -B -m Application.Final.legacy_live %*
)
exit /b %errorlevel%
