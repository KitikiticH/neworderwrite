@echo off
chcp 65001 >nul
title Order Shop - смена токена
cd /d "%~dp0"

if not exist venv\Scripts\python.exe (
    echo [ОШИБКА] Окружение не установлено.
    echo Сначала запустите Setup.bat
    echo.
    pause
    exit /b 1
)

venv\Scripts\python.exe firstrun.py

echo.
pause
