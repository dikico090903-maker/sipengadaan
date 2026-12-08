"""Uji alur kerja: penerimaan → batch → waste → selesai produksi.

Uji ini memakai database sungguhan, lalu mengembalikannya ke data awal.
Jalankan:  python tools/uji_alur.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import actions, calc, db  # noqa: E402

db.siapkan_database()
actions.reset_data()  # uji ini selalu mulai dari data Excel asli
awal = calc.ringkasan()

print("1. Catat penerimaan bahan")
pb_ikan = actions.tambah_penerimaan(
    tanggal=pd.Timestamp("2026-12-01").date(),
    id_pemasok="PS-01",
    kode_bahan="BB-01",
    grade="A",
    qty_dikirim=120,
    qty_ditolak=5,
    suhu_C=1.5,
    alasan_tolak="Sebagian ikan suhu di atas 4 C dan mata keruh",
    harga_satuan=90_000,
    petugas="Andi",
)
pb_telur = actions.tambah_penerimaan(
    tanggal=pd.Timestamp("2026-12-01").date(),
    id_pemasok="PS-03",
    kode_bahan="BB-02",
    grade="Standar",
    qty_dikirim=1_500,
    qty_ditolak=0,
    suhu_C=None,
    alasan_tolak="-",
    harga_satuan=2_300,
    petugas="Rina",
)
stok = calc.stok_bahan().set_index("kode_bahan")
print(f"   {pb_ikan} · {pb_telur}")
print(f"   stok ikan {stok.loc['BB-01', 'stok_akhir']:.2f} kg, telur {stok.loc['BB-02', 'stok_akhir']:.0f} butir")

print("\n2. Buat batch PR-01 target 200 pack")
hasil_batch = actions.buat_batch(
    tanggal=pd.Timestamp("2026-12-02").date(),
    kode_produk="PR-01",
    target_pack=200,
    penanggung_jawab="Sari",
    pengirim="Andi",
    penerima="Sari",
)
print(f"   {hasil_batch['id_batch']} · {hasil_batch['no_surat_jalan']} · {len(hasil_batch['detail'])} baris pengeluaran")

detail = db.query(
    "SELECT p.kode_bahan, p.id_penerimaan_lot, i.tanggal, p.qty_keluar "
    "FROM pengeluaran_bahan p "
    "JOIN penerimaan_bahan i ON i.id_penerimaan = p.id_penerimaan_lot "
    "WHERE p.id_batch = ? ORDER BY p.id_detail",
    (hasil_batch["id_batch"],),
)
detail["umur"] = (pd.Timestamp("2026-12-02") - pd.to_datetime(detail["tanggal"])).dt.days
ikan = detail[detail["kode_bahan"] == "BB-01"]
print(f"   lot dipakai {len(detail)}, umur lot ikan {ikan['umur'].tolist()} hari (batas 4)")
assert ikan["umur"].max() <= 4, "Ikan diambil dari lot yang terlalu lama!"

waste = calc.waste_batch()
baris = waste[waste["id_batch"] == hasil_batch["id_batch"]]
assert len(baris) == 4, "Baris kebutuhan batch baru harus 4"
print("   rencana vs keluar:")
for r in baris.itertuples():
    print(f"     {r.nama_bahan:22s} rencana {r.rencana_qty:7.2f} keluar {r.qty_keluar_gudang:7.2f} status {r.status_waste}")

print("\n3. Catat waste (ikan 45 kg, sisa 2 kg)")
nilai = {
    r.id_kebutuhan: (45.0, 2.0) if r.kode_bahan == "BB-01" else (0.0, 0.0)
    for r in baris.itertuples()
}
actions.simpan_waste(hasil_batch["id_batch"], nilai)
baris = calc.waste_batch()
baris = baris[baris["id_batch"] == hasil_batch["id_batch"]]
ikan = baris[baris["kode_bahan"] == "BB-01"].iloc[0]
print(f"   waste ikan {ikan.waste_persen:.1%} · status {ikan.status_waste} · terpakai {ikan.qty_terpakai:.2f}")

print("\n4. Selesaikan batch (194 diproduksi, 3 reject, 190 diterima)")
selesai = actions.selesaikan_batch(
    id_batch=hasil_batch["id_batch"],
    tanggal=pd.Timestamp("2026-12-03").date(),
    qty_diproduksi=194,
    qty_reject=3,
    qty_diterima_gudang_jadi=190,
    petugas_gudang_jadi="Maya",
    pengirim="Sari",
    penerima="Maya",
)
print(f"   {selesai['id_hasil']} · {selesai['no_surat_jalan']} · selisih {selesai['selisih']}")

batch = calc.batch_produksi()
baris_batch = batch[batch["id_batch"] == hasil_batch["id_batch"]].iloc[0]
print(f"   status batch: {baris_batch.status} · masuk gudang {baris_batch.pack_diterima:.0f}")
assert baris_batch.status == "Selesai"

print("\n5. Bandingkan ringkasan")
akhir = calc.ringkasan()
for kunci in ("jumlah_penerimaan", "total_diproduksi", "stok_produk_jadi", "surat_jalan"):
    print(f"   {kunci:22s} {awal[kunci]} → {akhir[kunci]}")

stok = calc.stok_bahan().set_index("kode_bahan")
print(f"   stok ikan setelah produksi: {stok.loc['BB-01', 'stok_akhir']:.2f} kg")

print("\n6. Kembalikan database ke data awal")
actions.reset_data()
pulih = calc.ringkasan()
for kunci in ("jumlah_penerimaan", "total_diproduksi", "stok_produk_jadi", "surat_jalan"):
    assert awal[kunci] == pulih[kunci], f"{kunci} tidak kembali ke nilai awal"
print("   data awal pulih, semua angka sama")
print("\nALUR BERHASIL")
