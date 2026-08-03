@echo off
chcp 65001 >nul
title Order Shop - HTTPS-туннель
cd /d "%~dp0"

set "CF=cloudflared.exe"
set "CFURL=https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"

echo.
echo ===========================
echo   HTTPS-туннель для Platega
echo ===========================
echo.
echo Даёт публичный адрес с настоящим сертификатом.
echo Белый IP и настройка роутера не нужны.
echo.

if exist "%CF%" goto :run

echo Скачиваем cloudflared (около 40 МБ, один раз)...
powershell -NoProfile -Command ^
  "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%CFURL%' -OutFile '%CF%'"
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Не удалось скачать. Проверьте интернет.
    pause
    exit /b 1
)
echo Готово.
echo.

:run
echo Проверяем, запущен ли бот...
powershell -NoProfile -Command ^
  "try { $r = Invoke-WebRequest -Uri 'http://localhost:8080/health' -TimeoutSec 5 -UseBasicParsing; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo.
    echo [ВНИМАНИЕ] Бот не отвечает на localhost:8080
    echo Сначала запустите Start.bat в отдельном окне, иначе туннель
    echo будет вести в никуда.
    echo.
    pause
)

echo.
echo ===========================
echo   Туннель запускается
echo ===========================
echo.
echo Ниже появится адрес вида:
echo    https://что-то-случайное.trycloudflare.com
echo.
echo Этот адрес нужно вписать в ДВУХ местах:
echo   1. В боте: /apanel - Реквизиты оплаты - Platega - Callback URL
echo   2. В личном кабинете Platega - Настройки проекта - Callback URL
echo.
echo ВАЖНО: окно не закрывать. Закроете - туннель пропадёт,
echo и при следующем запуске адрес будет другим.
echo.
echo ---------------------------------------------------------
echo.

"%CF%" tunnel --url http://localhost:8080

echo.
echo Туннель остановлен.
pause
