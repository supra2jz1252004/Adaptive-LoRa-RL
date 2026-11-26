@echo off
setlocal
cd /d "%~dp0"
echo FULL72 two-config SYNTHETIC regression: original IDs 1 and 25 only.
echo This test does not open COM ports or transmit; live learning data is untouched.
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" -B -m unittest Tests.Unit.test_two_config_field -v
) else (
  python -B -m unittest Tests.Unit.test_two_config_field -v
)
exit /b %errorlevel%
