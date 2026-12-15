@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting JFET Analyzer...
python main.py
echo.
pause
