@echo off
setlocal
where ollama >nul 2>nul
if errorlevel 1 (echo Install Ollama for Windows, open it, then retry.& pause& exit /b 1)
echo Downloading compact default model qwen3:1.7b
ollama pull qwen3:1.7b
if errorlevel 1 (echo Model download failed.& pause& exit /b 1)
echo Model ready. Run start.bat.
pause
