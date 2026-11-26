@echo off
setlocal
cd /d "%~dp0"
echo Portable FULL72 receiver dashboard. Default: 30 minutes, read only.
echo Select the current RX port when prompted. The TX USB port is never opened.
echo Field/commissioning control requires a verified RF scope and the existing ARM confirmation.
call "%~dp0Start_Legacy_Live.bat" --rx-only --firmware-profile PORTABLE_V2_FULL72 --seconds 1800 %*
exit /b %errorlevel%
