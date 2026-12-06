@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Run-Ziply.bat first to set up the environment.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" context_menu.py install %*
set "result=%errorlevel%"
pause
exit /b %result%
