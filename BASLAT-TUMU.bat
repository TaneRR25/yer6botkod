@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Yer6Bot - Tum Sistem

echo Once web sitesi aciliyor...
start "Yer6Bot Site" cmd /k "cd /d ^"%CD%^" ^&^& call BASLAT-SITE.bat"
timeout /t 2 /nobreak >nul
echo Simdi Telegram botu aciliyor...
call BASLAT-BOT.bat
