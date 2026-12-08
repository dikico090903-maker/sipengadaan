@echo off
setlocal
title SiPengadaan - siapkan paket offline
cd /d "%~dp0"

echo.
echo   Menyiapkan folder "wheels" berisi semua paket, supaya aplikasi bisa
echo   dipasang di laptop lain tanpa internet.
echo.

python -m pip download -r requirements.txt -d wheels
if errorlevel 1 (
  echo   Gagal mengunduh paket. Periksa koneksi internet lalu coba lagi.
  pause
  exit /b 1
)

echo.
echo   Selesai. Salin seluruh folder aplikasi (termasuk folder wheels) ke flashdisk,
echo   lalu di laptop tujuan cukup dobel klik "Jalankan Aplikasi.bat".
echo.
pause
endlocal
