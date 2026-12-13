@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Yer6Bot - Site

if not exist ".venv\Scripts\python.exe" (
  echo Ilk kurulum yapilmamis. KURULUM.bat aciliyor...
  call KURULUM.bat
)

if not exist ".venv\Scripts\python.exe" (
  echo [HATA] Python ortami hazir degil.
  pause
  exit /b 1
)

echo Yer6Bot sitesi baslatiliyor...
set "PYTHONPATH=%CD%\backend"
start "Yer6Bot API ve Site" cmd /k "cd /d ^"%CD%^" ^&^& set PYTHONPATH=%CD%\backend ^&^& .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8000"
echo Site tarayicida acildi: http://127.0.0.1:8000
echo Durdurmak icin acilan siyah pencerede CTRL+C tuslayin.
pause
