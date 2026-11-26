@echo off
setlocal
cd /d "%~dp0"
if "%~3"=="" (
 echo USAGE: %~nx0 COM3 "C:\path\to\reviewed_scope.json" "actual operating scope reference"
 echo Requires physical commissioning PASS on BOTH configurations 1 and 25.
 exit /b 2
)
set "RX=%~1"
set "QUAL=%~2"
set "SCOPE=%~3"
if not exist "%QUAL%" (
 echo Scope file not found: "%QUAL%". Nothing was transmitted.
 exit /b 2
)
echo Automatic supervised mode: only original configurations 1 and 25; maximum two SETs.
echo Without valid RF and physical commissioning evidence the supervisor HOLDS/REJECTS.
call "%~dp0Start_Portable_LoRa.bat" --rx "%RX%" --seconds 3300 --scenario two-config-walk --allowed 1,25 --field --qualification-file "%QUAL%" --rf-scope "%SCOPE%" --max-switches 2
exit /b %errorlevel%
