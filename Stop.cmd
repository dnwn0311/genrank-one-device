@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -File "%~dp0start.ps1" -StopServer
if errorlevel 1 pause
