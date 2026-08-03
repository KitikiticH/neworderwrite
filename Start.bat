@echo off
chcp 65001 >nul
title Order Shop - бот запущен
cd /d "%~dp0"

if not exist venv\Scripts\python.exe (
    echo [ОШИБКА] Окружение не установлено.
    echo Сначала запустите Setup.bat
    echo.
    pause
    exit /b 1
)

echo ================================================
echo   Order Shop запускается
echo   Остановить - закрыть окно или Ctrl+C
echo ================================================
echo.

venv\Scripts\python.exe main.py

echo.
echo Бот остановлен.
pause
