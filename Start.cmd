@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if exist "runtime\python.exe" goto portable
if exist ".venv\Scripts\python.exe" goto install

py -3.12 -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
if errorlevel 1 goto try_python
py -3.12 -m venv .venv
if errorlevel 1 goto failed
goto install

:try_python
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
if errorlevel 1 goto missing_python
python -m venv .venv
if errorlevel 1 goto failed

:install
echo Проверяем компоненты приложения...
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install -q -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -I -B run_local.py %*
if errorlevel 1 goto failed
exit /b 0

:portable
"runtime\python.exe" -I -B run_local.py %*
if errorlevel 1 goto failed
exit /b 0

:missing_python
echo Для запуска из исходников установите Python 3.12 по инструкции в README.md.
pause
exit /b 1

:failed
echo.
echo Приложение не запустилось. Скопируйте сообщение выше перед обращением за помощью.
pause
exit /b 1
