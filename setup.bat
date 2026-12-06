@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Install Python 3.11 64-bit with PATH enabled.& pause& exit /b 1)
py -3.11 --version >nul 2>nul
if errorlevel 1 (echo Python 3.11 not found.& pause& exit /b 1)
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Core setup complete. Next run setup_model.bat.
pause
exit /b 0
:failed
echo Setup failed. Copy the error text and send it for troubleshooting.
pause
exit /b 1
