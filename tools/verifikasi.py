"""Verifikasi angka prototipe terhadap sheet `ringkasan` pada file Excel asli.

Jalankan:  python tools/verifikasi.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import calc, db

db.siapkan_database()

r = calc.ringkasan()
stok = calc.stok_bahan().set_index("kode_bahan")
waste = calc.waste_batch()
produk = calc.stok_produk_jadi().set_index("kode_produk")
hasil = calc.hasil_produksi()

ekspektasi = {
    "jumlah_penerimaan": 163,
    "nilai_pengadaan": 534_848_100,
    "penerimaan_ada_tolak": 39,
    "ikan_diterima_kg": 4918.7,
    "jumlah_batch": 77,
    "batch_selesai": 76,
    "surat_jalan": 153,
    "total_diproduksi": 12548,
    "total_reject": 299,
    "stok_produk_jadi": 12235,
    "bahan_di_bawah_minimum": 2,
    "waste_melebihi_standar": 12,
    "waste_belum_diisi": 4,
    "selisih_serah_terima": 8,
}

gagal = 0
for kunci, target in ekspektasi.items():
    nilai = r[kunci]
    cocok = abs(float(nilai) - float(target)) < 0.05
    gagal += not cocok
    tanda = "OK  " if cocok else "BEDA"
    print(f"{tanda} {kunci:28s} app={nilai!r:>14} excel={target!r}")

print(f"\nWaste ikan rata-rata tertimbang: {r['waste_ikan_rata_rata']:.4f} (excel 0.6005)")
gagal += abs(r["waste_ikan_rata_rata"] - 0.600548648926333) > 1e-9

stok_target = {"BB-01": 3.2, "BB-02": 81, "BB-03": 114.1, "BB-04": 19.34}
print("\nStok akhir:")
for kode, target in stok_target.items():
    aktual = round(float(stok.loc[kode, "stok_akhir"]), 2)
    cocok = abs(aktual - target) < 0.05
    gagal += not cocok
    print(f"  {'OK  ' if cocok else 'BEDA'} {kode}: app={aktual} excel={target}")

status_target = {"Wajar": 292, "Melebihi standar": 12, "Belum diisi": 4}
print("\nStatus waste:")
hitung = waste["status_waste"].value_counts().to_dict()
for status, target in status_target.items():
    aktual = int(hitung.get(status, 0))
    cocok = aktual == target
    gagal += not cocok
    print(f"  {'OK  ' if cocok else 'BEDA'} {status}: app={aktual} excel={target}")

print("\nStok produk jadi:")
for kode, target in {"PR-01": 4200, "PR-02": 4163, "PR-03": 3872}.items():
    aktual = int(produk.loc[kode, "stok_gudang_jadi"])
    cocok = aktual == target
    gagal += not cocok
    print(f"  {'OK  ' if cocok else 'BEDA'} {kode}: app={aktual} excel={target}")

print(f"\nBaris hasil produksi: {len(hasil)} (excel 76)")
print("SEMUA COCOK" if not gagal else f"{gagal} ANGKA TIDAK COCOK")
sys.exit(1 if gagal else 0)
