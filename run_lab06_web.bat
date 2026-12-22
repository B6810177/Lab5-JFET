@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting Lab 06 Web UI...
echo Open http://127.0.0.1:8006
python lab06_web.py
echo.
pause
