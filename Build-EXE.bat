@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>&1
    if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-build.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pytest -q
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --collect-all tkinterdnd2 --collect-all customtkinter --icon "assets\Ziply.ico" --add-data "assets\Ziply.ico;assets" --name Ziply --version-file windows-version.txt main.py
if errorlevel 1 goto failed
if not exist "dist\Ziply\Ziply.exe" goto failed
echo Build complete: dist\Ziply\Ziply.exe
echo Keep the entire dist\Ziply folder together, including _internal.
exit /b 0
:failed
echo Build failed. Review the errors above.
exit /b 1
