"""Uji cepat: semua halaman harus tampil tanpa exception.

Jalankan:  python tools/uji_halaman.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
HALAMAN = [
    "app_pages/dashboard.py",
    "app_pages/gudang_bahan_baku.py",
    "app_pages/produksi.py",
    "app_pages/gudang_jadi.py",
    "app_pages/laporan.py",
    "app_pages/master_data.py",
]

gagal = 0
for halaman in HALAMAN:
    at = AppTest.from_file(str(ROOT / halaman), default_timeout=90)
    at.run()
    error = [e.value for e in at.exception]
    if error:
        gagal += 1
        print(f"GAGAL {halaman}")
        for pesan in error:
            print("   ", pesan)
    else:
        jumlah_tabel = len(at.dataframe) + len(at.table)
        print(f"OK    {halaman}  (tabel: {jumlah_tabel}, metric: {len(at.metric)})")

# Halaman utama dengan navigasi
at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=90)
at.run()
if at.exception:
    gagal += 1
    print("GAGAL streamlit_app.py")
    for e in at.exception:
        print("   ", e.value)
else:
    print(f"OK    streamlit_app.py  (metric: {len(at.metric)})")

print("\nSEMUA HALAMAN TAMPIL" if not gagal else f"\n{gagal} HALAMAN GAGAL")
sys.exit(1 if gagal else 0)
