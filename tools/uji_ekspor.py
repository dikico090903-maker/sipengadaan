"""Uji ekspor Excel: file terbentuk, sheet lengkap, dan angka ringkasan benar.

Jalankan:  python tools/uji_ekspor.py
"""

import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import calc, export  # noqa: E402

mulai, selesai = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-11-30")
isi = export.buat_excel(mulai, selesai)
print(f"Ukuran file: {len(isi) / 1024:.0f} KB · nama: {export.nama_berkas(mulai, selesai)}")

jalur = Path(__file__).resolve().parent / "_contoh_laporan.xlsx"
jalur.write_bytes(isi)

wb = openpyxl.load_workbook(jalur)
print(f"Jumlah sheet: {len(wb.sheetnames)}")
for nama in wb.sheetnames:
    ws = wb[nama]
    print(f"  {nama:26s} {ws.max_row - 1:>4} baris · freeze={ws.freeze_panes}")

ws = wb["Ringkasan"]
print("\nIsi sheet Ringkasan (10 baris awal):")
for baris in ws.iter_rows(min_row=1, max_row=12, max_col=2, values_only=True):
    if any(baris):
        print("  ", baris)

# Bandingkan dengan data aplikasi
penerimaan = calc.penerimaan()
nilai = float(penerimaan["total_nilai_Rp"].sum())
sel_nilai = None
for baris in ws.iter_rows(min_row=1, max_col=2):
    if baris[0].value == "Nilai pengadaan bahan baku (Rp)":
        sel_nilai = baris[1].value
print(f"\nNilai pengadaan di Excel: {sel_nilai} · di aplikasi: {nilai}")
assert abs(float(sel_nilai) - nilai) < 1, "Nilai pengadaan tidak cocok"

# Cek format angka & warna header
sheet = wb["Penerimaan bahan"]
header = {c.value: c.column for c in sheet[3]}
for kolom in ("harga_satuan", "total_nilai_Rp", "tanggal"):
    sel = sheet.cell(row=4, column=header[kolom])
    print(f"Format {kolom:16s}: {sel.number_format!r}")
sheet_w = wb["Kebutuhan & waste"]
header_w = {c.value: c.column for c in sheet_w[3]}
sel_persen = sheet_w.cell(row=4, column=header_w["waste_persen"])
print(f"Format waste_persen  : {sel_persen.number_format!r}")
print(f"Warna header: {sheet['A3'].fill.fgColor.rgb} · tebal: {sheet['A3'].font.bold}")

# Sheet terpilih saja
isi_kecil = export.buat_excel(mulai, selesai, bagian=["Penerimaan bahan", "Stok bahan baku"])
wb2 = openpyxl.load_workbook(__import__("io").BytesIO(isi_kecil))
print(f"\nEkspor bagian terpilih → sheet: {wb2.sheetnames}")
assert "Penerimaan bahan" in wb2.sheetnames

jalur.unlink()
print("\nEKSPOR EXCEL BERHASIL")
