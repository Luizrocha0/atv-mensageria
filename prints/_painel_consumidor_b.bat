@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo === TERMINAL 2: CONSUMIDOR B ===
echo $ python consumidor.py
.\.venv\Scripts\python.exe consumidor.py --max-seconds 44 --delay 0.25
echo.
echo [Consumidor B concluido]