@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 2
".venv\Scripts\python.exe" -B Tools\Diagnostics\run_final_tests.py --all %*
exit /b %errorlevel%
