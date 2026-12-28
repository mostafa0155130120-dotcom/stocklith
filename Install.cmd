@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -File "%~dp0Install.ps1"
if errorlevel 1 echo You can also launch Malek.exe directly from the extracted folder.
pause
