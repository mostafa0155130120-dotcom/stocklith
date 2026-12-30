@echo off
cd /d "%~dp0"
title Malek - Local Inventory
echo Open http://127.0.0.1:18651 in Chrome. Keep this window open.
if exist "runtime\python\python.exe" (
 "runtime\python\python.exe" -X utf8 server.py
) else if exist "%USERPROFILE%\miniconda3\python.exe" (
 "%USERPROFILE%\miniconda3\python.exe" -X utf8 server.py
) else (
 py -3.14 -X utf8 server.py
)
if errorlevel 1 pause
