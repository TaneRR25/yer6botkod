@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Yer6Bot - Ilk Kurulum

echo.
echo ============================================
echo        YER6BOT - ILK KURULUM
echo ============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo [HATA] Python bulunamadi.
  echo Python 3.11 veya sonraki surumu yukleyip "Add Python to PATH" secenegini isaretleyin.
  start "" "https://www.python.org/downloads/"
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Sanal ortam olusturuluyor...
  py -3 -m venv .venv
  if errorlevel 1 (
    echo [HATA] Sanal ortam olusturulamadi.
    pause
    exit /b 1
  )
) else (
  echo [1/3] Sanal ortam zaten hazir.
)

echo [2/3] Gerekli kutuphaneler yukleniyor...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [HATA] Kutuphaneler yuklenemedi. Internet baglantinizi kontrol edin.
  pause
  exit /b 1
)

if not exist ".env" (
  echo [3/3] Ayar dosyasi olusturuluyor...
  copy /Y ".env.example" ".env" >nul
  echo.
  echo [ONEMLI] .env dosyasi Not Defteri ile acilacak.
  echo FOUNDER_EMAIL ve FOUNDER_PASSWORD ile site kurucu girisini ayarlayin.
  echo BOT_TOKEN, FOUNDER_TELEGRAM_ID, JWT_SECRET ve SMTP alanlarini doldurun.
  start "" notepad ".env"
) else (
  echo [3/3] .env dosyasi bulundu; ayarlar korunuyor.
)

echo.
echo Kurulum tamamlandi.
echo Visual Studio Code icinde bu klasoru acin ve F5 tusuna basin.
echo Sadece site arayuzunu gormek icin BASLAT-SITE.bat dosyasina cift tiklayin.
echo.
pause
