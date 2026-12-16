@echo off
REM Puts the PC back to stock Windows. Asks before each group,
REM or does everything at once - it asks which when it starts.
net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
cd /d "%~dp0"
py reset_to_windows.py
echo.
pause
