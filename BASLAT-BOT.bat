@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Yer6Bot - Telegram Botu

if not exist ".venv\Scripts\python.exe" (
  echo Ilk kurulum yapilmamis. Once KURULUM.bat dosyasini calistirin.
  pause
  exit /b 1
)

if not exist ".env" (
  echo [HATA] .env dosyasi yok. KURULUM.bat dosyasini calistirin.
  pause
  exit /b 1
)

findstr /B /C:"BOT_TOKEN=PASTE" ".env" >nul
if not errorlevel 1 (
  echo [HATA] .env icindeki BOT_TOKEN alani doldurulmamis.
  start "" notepad ".env"
  pause
  exit /b 1
)

findstr /B /C:"FOUNDER_TELEGRAM_ID=123456789" ".env" >nul
if not errorlevel 1 (
  echo [HATA] .env icindeki FOUNDER_TELEGRAM_ID alanina sayisal Telegram ID'nizi yazin.
  start "" notepad ".env"
  pause
  exit /b 1
)

echo Telegram botu baslatiliyor...
set "PYTHONPATH=%CD%\backend"
".venv\Scripts\python.exe" -m bot.main
echo.
echo Bot durdu. Yukaridaki hata mesajini kontrol edin.
pause
