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
echo Адрес появится ниже и запишется в tunnel-url.txt —
echo бот подхватит его сам при следующем запуске и пришлёт
echo администраторам в Telegram.
echo.
echo Вписать вручную нужно только в ЛК Platega:
echo   Настройки проекта - Callback URL
echo.
echo ВАЖНО: окно не закрывать. Закроете - туннель пропадёт,
echo и при следующем запуске адрес будет другим.
echo.
echo ---------------------------------------------------------
echo.

if exist tunnel-url.txt del /q tunnel-url.txt

powershell -NoProfile -Command ^
  "& '.\%CF%' tunnel --url http://localhost:8080 2>&1 | ForEach-Object { $line = $_.ToString(); Write-Host $line; if ($line -match 'https://[a-z0-9-]+\.trycloudflare\.com') { $matches[0] | Out-File -FilePath 'tunnel-url.txt' -Encoding ascii -NoNewline; Write-Host ''; Write-Host '>>> Адрес сохранён в tunnel-url.txt:' -ForegroundColor Green; Write-Host (''+$matches[0]+'/platega/callback') -ForegroundColor Green; Write-Host '' } }"

if exist tunnel-url.txt del /q tunnel-url.txt

echo.
echo Туннель остановлен, адрес больше не действителен.
pause
