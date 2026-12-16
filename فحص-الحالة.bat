@echo off
REM Reads what Windows is set to right now and compares it with the
REM stock values. It changes nothing.
net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
cd /d "%~dp0"
py check_state.py
echo.
pause
