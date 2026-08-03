@echo off
chcp 65001 >nul
title Order Shop - обновление
cd /d "%~dp0"

set "REPO=https://github.com/KitikiticH/neworderwrite/archive/refs/heads/main.zip"
set "TMPDIR=%TEMP%\ordershop_update"

echo.
echo ===========================
echo   Обновление Order Shop
echo ===========================
echo.
echo Ваши настройки, база и ключ админки не пострадают:
echo   .env, database\*.db, adm-key.txt, logger\log.txt
echo.

if not exist venv\Scripts\python.exe (
    echo [ОШИБКА] Окружение не установлено. Сначала запустите Setup.bat
    echo.
    pause
    exit /b 1
)

echo [1/4] Скачиваем свежую версию...
if exist "%TMPDIR%" rmdir /s /q "%TMPDIR%"
mkdir "%TMPDIR%"
powershell -NoProfile -Command ^
  "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%REPO%' -OutFile '%TMPDIR%\main.zip'"
if errorlevel 1 (
    echo [ОШИБКА] Не удалось скачать. Проверьте интернет.
    pause
    exit /b 1
)

echo [2/4] Распаковываем...
powershell -NoProfile -Command ^
  "$ErrorActionPreference='Stop'; Expand-Archive -Path '%TMPDIR%\main.zip' -DestinationPath '%TMPDIR%' -Force"
if errorlevel 1 (
    echo [ОШИБКА] Не удалось распаковать архив.
    pause
    exit /b 1
)

set "SRC=%TMPDIR%\neworderwrite-main"
if not exist "%SRC%\main.py" (
    echo [ОШИБКА] В архиве нет main.py — проверьте адрес репозитория.
    pause
    exit /b 1
)

echo [3/4] Копируем файлы...
robocopy "%SRC%" "%CD%" /E /XF .env adm-key.txt *.db log.txt /XD venv .venv __pycache__ .git >nul
if errorlevel 8 (
    echo [ОШИБКА] Не удалось скопировать файлы.
    pause
    exit /b 1
)

echo [4/4] Обновляем библиотеки...
venv\Scripts\python.exe -m pip install -r requirements.txt --quiet --upgrade
if errorlevel 1 (
    echo [ВНИМАНИЕ] Библиотеки обновить не удалось, но код обновлён.
)

rmdir /s /q "%TMPDIR%"

echo.
echo ===========================
echo   Обновление завершено
echo ===========================
echo.
echo Запустите бота: Start.bat
echo.
pause
