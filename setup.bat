@echo off
setlocal
cd /d "%~dp0"
echo ================================================
echo JARVIS v0.8 - Core Setup
echo ================================================
where py >nul 2>nul
if errorlevel 1 goto no_launcher
py -3.11 --version >nul 2>nul
if errorlevel 1 goto no_python
if exist .venv\Scripts\python.exe goto install
py -3.11 -m venv .venv
if errorlevel 1 goto failed
:install
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Core setup complete.
echo Next: install Ollama, then run setup_model.bat once.
echo Then double-click start.bat.
pause
exit /b 0
:no_launcher
echo Python Launcher not found. Install Python 3.11 64-bit and enable the PATH option.
goto failed
:no_python
echo Python 3.11 not found. Install Python 3.11 64-bit, then run setup.bat again.
goto failed
:failed
echo.
echo Setup failed. Copy the full error text and send it for troubleshooting.
pause
exit /b 1
