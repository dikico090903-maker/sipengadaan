@echo off
setlocal
title SiPengadaan - Pengadaan Bahan Baku
cd /d "%~dp0"

set PYTHON=python
%PYTHON% -c "import sys" >nul 2>nul
if errorlevel 1 (
  echo.
  echo   Python belum terpasang di laptop ini.
  echo   1. Unduh dari https://www.python.org/downloads/  ^(centang "Add Python to PATH"^)
  echo   2. Pasang, lalu dobel klik file ini lagi.
  echo.
  pause
  exit /b 1
)

rem Lingkungan aplikasi bisa rusak bila folder disalin dari laptop lain: buat ulang.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
  if errorlevel 1 rmdir /s /q ".venv"
)

if not exist ".venv\Scripts\python.exe" (
  echo.
  echo   Persiapan pertama kali: membuat lingkungan aplikasi...
  %PYTHON% -m venv --system-site-packages .venv
  if errorlevel 1 (
    echo   Gagal membuat lingkungan aplikasi.
    pause
    exit /b 1
  )
)

".venv\Scripts\python.exe" -c "import streamlit" >nul 2>nul
if errorlevel 1 (
  rem Bila folder "wheels" ada (hasil siapkan_offline.bat), pasang tanpa internet.
  if exist "wheels" (
    echo   Memasang paket dari folder wheels ^(tanpa internet^)...
    ".venv\Scripts\python.exe" -m pip install --no-index --find-links wheels -r requirements.txt
  ) else (
    echo   Memasang paket yang dibutuhkan ^(sekali saja, butuh internet^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  )
  if errorlevel 1 (
    echo   Pemasangan paket gagal. Periksa koneksi internet lalu coba lagi.
    pause
    exit /b 1
  )
)

".venv\Scripts\python.exe" app.py %*
if errorlevel 1 pause
endlocal
