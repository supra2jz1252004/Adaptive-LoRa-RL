@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="--self-test" goto selftest
echo DEMO8: 8 independent IDs, 433.920 MHz, 2/6 dBm. Receiver-only dashboard.
echo Default: automatic functional commissioning and RL after operator confirmation.
echo Use --read-only for monitoring without ARM or SET. No RF paperwork parameters.
"%~dp0.venv\Scripts\python.exe" -B -m Application.Final.portable_live --rx-only --demo8-launcher --rx COM3 --firmware-profile PORTABLE_V2_DEMO8 --seconds 3300 --max-switches 4 --output "%~dp0Runtime\DEMO8" %*
exit /b %errorlevel%
:selftest
"%~dp0.venv\Scripts\python.exe" -B -m unittest Tests.Unit.test_demo8_preflight -v
exit /b %errorlevel%
