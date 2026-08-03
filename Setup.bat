@echo off
chcp 65001 >nul
title Order Shop - установка
cd /d "%~dp0"

echo.
echo ===========================
echo   установка зависимостей
echo ===========================
echo.

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto :found
where python >nul 2>nul
if not errorlevel 1 set "PY=python"
:found

if not defined PY (
    echo [ОШИБКА] Python не найден.
    echo.
    echo Установите Python 3.10 или новее: https://python.org/downloads
    echo При установке обязательно отметьте "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo [ОШИБКА] Нужен Python 3.10 или новее. Установлен:
    %PY% --version
    echo.
    echo Обновите Python: https://python.org/downloads
    echo.
    pause
    exit /b 1
)

echo [1/4] Python найден:
%PY% --version
echo.

echo [2/4] Создаём виртуальное окружение...
if exist venv\Scripts\python.exe goto :venvok
%PY% -m venv venv
if errorlevel 1 (
    echo [ОШИБКА] Не удалось создать окружение venv.
    pause
    exit /b 1
)
goto :venvdone
:venvok
echo       Уже существует, пропускаем.
:venvdone
echo.

echo [3/4] Устанавливаем библиотеки...
venv\Scripts\python.exe -m pip install --upgrade pip --quiet
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Не удалось установить библиотеки.
    echo Проверьте интернет и запустите Setup.bat заново.
    pause
    exit /b 1
)
echo.

echo [4/4] Готовим файл настроек...
if exist .env goto :envok
copy /Y .env.example .env >nul
echo       Создан .env
goto :envdone
:envok
echo       .env уже есть, не трогаем.
:envdone
echo.

findstr /r /c:"^TOKEN=.." .env >nul 2>nul
if not errorlevel 1 goto :hastoken

echo ===========================
echo   Теперь укажем токен бота
echo ===========================
echo.
venv\Scripts\python.exe firstrun.py
goto :done

:hastoken
echo ===========================
echo   Готово. Токен уже задан.
echo ===========================

:done
echo.
echo Запуск бота  - Start.bat
echo Смена токена - ChangeToken.bat
echo.
pause
