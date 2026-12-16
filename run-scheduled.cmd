@echo off
REM What the scheduled task runs: 'update', tried again up to twice, half an hour
REM apart, when it exits 75 (no usable link, or the City portal or Overpass did not
REM answer; nothing was published). Any other exit code stops here. Task Scheduler's
REM RestartCount does not do this: it counts a launched process as a success whatever
REM it exits with. ping does the waiting because timeout refuses a redirected stdin.
setlocal
cd /d "%~dp0" || exit /b 1
if not defined RETRY_WAIT_S set "RETRY_WAIT_S=1801"
set "TRIES=0"
:run
python run.py update
set "RC=%ERRORLEVEL%"
if not "%RC%"=="75" exit /b %RC%
if %TRIES% GEQ 2 exit /b %RC%
set /a TRIES+=1 >nul
echo [%DATE% %TIME%] exit %RC%, retry %TRIES% of 2 in half an hour
ping -n %RETRY_WAIT_S% 127.0.0.1 >nul
goto run
