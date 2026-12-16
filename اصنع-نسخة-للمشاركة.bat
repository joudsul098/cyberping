@echo off
REM Builds PingBoost.exe and zips it ready to send. All the work is in
REM build_share.py - batch files break on long commands.
cd /d "%~dp0"
py build_share.py
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo.
echo Something above failed. The last red lines say what.
pause
exit /b 1
