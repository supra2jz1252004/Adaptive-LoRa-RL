@echo off
cd /d "%~dp0"
call Run_Phase8B_Receiver_Mock_Demo.bat %*
exit /b %errorlevel%
