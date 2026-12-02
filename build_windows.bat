@echo off
setlocal
cd /d "%~dp0"
call setup_windows.bat || goto fail
".venv\Scripts\python.exe" -m pip install pyinstaller || goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --name PDFDesk app.py || goto fail
pause
exit /b 0
:fail
echo Build failed. See the error above.
pause
exit /b 1
