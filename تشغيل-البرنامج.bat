@echo off
REM Runs PingBoost from the source files, without building an .exe.
cd /d "%~dp0"
py main.py
if errorlevel 1 pause
