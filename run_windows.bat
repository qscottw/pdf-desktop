@echo off
setlocal
cd /d "%~dp0"
call setup_windows.bat || goto fail
".venv\Scripts\python.exe" app.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo PDF Desk startup failed. See the error above.
pause
exit /b 1
