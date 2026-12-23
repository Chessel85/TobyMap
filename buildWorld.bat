@echo off
rem Builds the World pack (P6-T58b). Finished stages are skipped, so running it again carries on where it stopped.
rem To pause, put no on the first line of continue.txt; to carry on, put yes and run this again.
setlocal
cd /d "%~dp0"
set PYTHONUNBUFFERED=1
.venv\Scripts\python.exe -m mapdata build world --away
if %ERRORLEVEL%==0 goto :done
if %ERRORLEVEL%==3 goto :paused
echo The build stopped. Trying once more, with 3 workers.
.venv\Scripts\python.exe -m mapdata build world --workers 3
if %ERRORLEVEL%==0 goto :done
if %ERRORLEVEL%==3 goto :paused
echo The World build failed twice. Ask Claude to read the log.
exit /b 1
:paused
echo The World build is paused. Run buildWorld.bat again to carry on.
exit /b 3
:done
echo The World build is finished.
exit /b 0
