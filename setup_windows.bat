@echo off
cd /d "%~dp0"
set "PDF_PY=%USERPROFILE%\miniconda3\envs\dbrt\python.exe"
if exist "%PDF_PY%" (
    call "%USERPROFILE%\miniconda3\condabin\conda.bat" activate dbrt
    if errorlevel 1 exit /b 1
    if not exist ".venv\Scripts\python.exe" (
        "%PDF_PY%" -m venv ".venv" || exit /b 1
    )
) else (
    if not exist ".venv\Scripts\python.exe" (
        where py >nul 2>nul
        if not errorlevel 1 (
            py -3 -m venv ".venv" || exit /b 1
        ) else (
            python -m venv ".venv" || exit /b 1
        )
    )
)
".venv\Scripts\python.exe" -c "import pymupdf; import PySide6.QtWidgets" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
)
exit /b 0
