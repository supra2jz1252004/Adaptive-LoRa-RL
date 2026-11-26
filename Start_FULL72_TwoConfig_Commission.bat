@echo off
setlocal
cd /d "%~dp0"
if "%~3"=="" (
 echo USAGE: %~nx0 COM3 "C:\path\to\reviewed_scope.json" "actual operating scope reference"
 echo No RF command is sent without independently verified scope and explicit READ/ARM confirmation.
 exit /b 2
)
set "RX=%~1"
set "QUAL=%~2"
set "SCOPE=%~3"
if not exist "%QUAL%" (
 echo Scope file not found: "%QUAL%". Nothing was transmitted.
 exit /b 2
)
echo Commissioning ONLY original configurations 1 and 25; maximum one SET.
echo The application still validates the genuine RF_SCOPE_1 record and requests READ/ARM approval.
call "%~dp0Start_Portable_LoRa.bat" --rx "%RX%" --seconds 3300 --scenario two-config-commission --allowed 1,25 --commission --qualification-file "%QUAL%" --rf-scope "%SCOPE%" --max-switches 1
exit /b %errorlevel%
