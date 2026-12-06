@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (
    echo Install Inno Setup 6 or add ISCC.exe to PATH first.
    exit /b 1
)
call Build-EXE.bat
if errorlevel 1 exit /b 1
"%ISCC%" Ziply.iss
if errorlevel 1 exit /b 1
if not exist "release\Ziply-Setup-0.9.0.exe" exit /b 1
echo Installer: release\Ziply-Setup-0.9.0.exe
exit /b 0
