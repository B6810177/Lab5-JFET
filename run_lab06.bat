@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting Lab 06 - FET Bias & Q-Point Analyzer...
python lab06_app.py
echo.
pause
