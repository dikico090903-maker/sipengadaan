#!/usr/bin/env bash
# Jalankan SiPengadaan di macOS / Linux:  ./jalankan.sh  (atau ./jalankan.sh --lan)
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo ""
  echo "  Python 3 belum terpasang. Pasang dulu (mis. 'sudo apt install python3 python3-venv'"
  echo "  atau unduh dari https://www.python.org/downloads/), lalu jalankan file ini lagi."
  exit 1
fi

# Lingkungan aplikasi bisa rusak bila folder disalin dari laptop lain: buat ulang.
if [ -x ".venv/bin/python" ] && ! .venv/bin/python -c "import sys" >/dev/null 2>&1; then
  rm -rf .venv
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "  Persiapan pertama kali: membuat lingkungan aplikasi..."
  python3 -m venv --system-site-packages .venv
fi

if ! .venv/bin/python -c "import streamlit" >/dev/null 2>&1; then
  if [ -d "wheels" ]; then
    echo "  Memasang paket dari folder wheels (tanpa internet)..."
    .venv/bin/python -m pip install --no-index --find-links wheels -r requirements.txt
  else
    echo "  Memasang paket yang dibutuhkan (sekali saja, butuh internet)..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
  fi
fi

exec .venv/bin/python app.py "$@"
