@echo off
rem Waits for the World build to finish, then builds San Diego, Louisville and England, matched with the new World pack.
rem Finished stages are skipped, so running it again carries on where it stopped.
rem To pause, put no on the first line of continue.txt; to carry on, put yes and run this again.
setlocal
cd /d "%~dp0"
set PYTHONUNBUFFERED=1
echo %DATE% %TIME% Waiting for the World build to finish.
.venv\Scripts\python.exe tools\wait_for_build.py world
if not %ERRORLEVEL%==0 goto :nowait
set FAILED=
for %%P in (san-diego louisville england) do (
  call :one %%P
  if errorlevel 3 goto :paused
)
if defined FAILED goto :failed
echo %DATE% %TIME% The regional builds are finished.
exit /b 0

:one
echo %DATE% %TIME% Starting %1.
.venv\Scripts\python.exe -m mapdata build %1 --away
if %ERRORLEVEL%==0 exit /b 0
if %ERRORLEVEL%==3 exit /b 3
echo %DATE% %TIME% The %1 build stopped. Trying once more, with 3 workers.
.venv\Scripts\python.exe -m mapdata build %1 --workers 3
if %ERRORLEVEL%==0 exit /b 0
if %ERRORLEVEL%==3 exit /b 3
echo %DATE% %TIME% The %1 build failed twice. Going on to the next pack.
set FAILED=%FAILED% %1
exit /b 0

:nowait
echo Could not watch the World build, so nothing was built. Ask Claude to read this.
exit /b 1
:paused
echo %DATE% %TIME% The regional builds are paused. Run buildRegions.bat again to carry on.
exit /b 3
:failed
echo %DATE% %TIME% These builds failed twice:%FAILED%. Ask Claude to read the logs.
exit /b 1
