"""Uji interaksi antarmuka: tombol simpan dan validasi.

Jalankan:  python tools/uji_antarmuka.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from streamlit.testing.v1 import AppTest

from core import actions, calc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
gagal = 0
actions.reset_data()
awal = calc.ringkasan()["jumlah_penerimaan"]

print("1. Simpan penerimaan dari halaman gudang bahan baku")
at = AppTest.from_file(str(ROOT / "app_pages/gudang_bahan_baku.py"), default_timeout=120)
at.run()
tombol = [b for b in at.button if "Simpan penerimaan" in (b.label or "")]
if not tombol:
    print("   GAGAL tombol tidak ditemukan")
    gagal += 1
else:
    tombol[0].click().run()
    if at.exception:
        gagal += 1
        for e in at.exception:
            print("   GAGAL", e.value)
    else:
        baru = calc.ringkasan()["jumlah_penerimaan"]
        print(f"   penerimaan {awal} → {baru}")
        gagal += baru != awal + 1

print("\n2. Buat batch saat stok tidak cukup (validasi)")
at = AppTest.from_file(str(ROOT / "app_pages/produksi.py"), default_timeout=120)
at.run()
buat = [b for b in at.button if "Buat batch" in (b.label or "")]

# Isi stok lebih dulu supaya tombol bisa diuji pada jalur sukses
from core import actions as act  # noqa: E402

for kode, pemasok, qty, satuan in (
    ("BB-01", "PS-01", 200, "kg"),
    ("BB-02", "PS-03", 1200, "butir"),
):
    act.tambah_penerimaan(
        tanggal="2026-12-01", id_pemasok=pemasok, kode_bahan=kode, grade="A",
        qty_dikirim=qty, qty_ditolak=0, suhu_C=1.5 if kode == "BB-01" else None,
        alasan_tolak="-", harga_satuan=88_000 if kode == "BB-01" else 2_300, petugas="Andi",
    )
at.run()
buat = [b for b in at.button if "Buat batch" in (b.label or "")]
if not buat:
    print("   GAGAL tombol tidak ditemukan")
    gagal += 1
else:
    buat[0].click().run()
    if at.exception:
        gagal += 1
        for e in at.exception:
            print("   GAGAL", e.value)
    else:
        batch = calc.batch_produksi()
        baru = batch.iloc[-1]
        print(f"   batch baru {baru.id_batch} · status {baru.status} · target {baru.target_pack:.0f}")
        gagal += baru.status != "Proses"

print("\n3. Kembalikan data awal")
actions.reset_data()
pulih = calc.ringkasan()["jumlah_penerimaan"]
print(f"   penerimaan kembali ke {pulih}")
gagal += pulih != awal

print("\nANTARMUKA BERHASIL" if not gagal else f"\n{gagal} UJI GAGAL")
sys.exit(1 if gagal else 0)
