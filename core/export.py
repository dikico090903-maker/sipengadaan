"""Ekspor laporan Excel berformat (siap dilampirkan di laporan PBL)."""

from __future__ import annotations

import io
from datetime import datetime

import pandas as pd

from core import calc

KOLOM_TANGGAL = {"tanggal", "tanggal_mulai", "tgl_kedaluwarsa", "bulan", "tanggal_lot"}
KOLOM_PERSEN = {
    "waste_persen", "reject_persen", "toleransi_reject", "waste_standar",
    "capaian_persen", "proporsi",
}
KOLOM_RUPIAH = {
    "total_nilai_Rp", "harga_satuan", "harga_acuan_per_satuan", "nilai",
    "nilai_pengadaan_Rp", "total_nilai",
}

HIJAU_TUA = "14532D"
HIJAU_MUDA = "EAF3EC"
ABU_BARIS = "F7FAF7"


def _format_kolom(nama: str, seri: pd.Series) -> str | None:
    if nama in KOLOM_TANGGAL or pd.api.types.is_datetime64_any_dtype(seri):
        return "DD/MM/YYYY"
    if nama in KOLOM_PERSEN:
        return "0.0%"
    if nama in KOLOM_RUPIAH:
        return "#,##0"
    if pd.api.types.is_numeric_dtype(seri):
        isi = seri.dropna()
        if not isi.empty and (isi % 1 == 0).all():
            return "#,##0"
        return "#,##0.00"
    return None


def _tulis_tabel(
    ws, df: pd.DataFrame, mulai_baris: int = 1, judul: str | None = None, pakai_filter: bool = True
):
    """Tulis DataFrame ke worksheet dengan header berwarna, filter, dan format."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    tepi = Side(style="thin", color="E2E8E3")
    border = Border(left=tepi, right=tepi, top=tepi, bottom=tepi)
    baris = mulai_baris

    if judul:
        sel = ws.cell(row=baris, column=1, value=judul)
        sel.font = Font(bold=True, size=13, color=HIJAU_TUA)
        baris += 2

    kolom = list(df.columns)
    if not kolom:
        ws.cell(row=baris, column=1, value="(tidak ada data pada periode ini)")
        return

    for j, nama in enumerate(kolom, start=1):
        sel = ws.cell(row=baris, column=j, value=nama)
        sel.font = Font(bold=True, color="FFFFFF", size=10)
        sel.fill = PatternFill("solid", fgColor=HIJAU_TUA)
        sel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sel.border = border
    ws.row_dimensions[baris].height = 26
    header = baris
    baris += 1

    for i, rek in enumerate(df.itertuples(index=False, name=None)):
        for j, nilai in enumerate(rek, start=1):
            if hasattr(nilai, "item"):  # numpy scalar → tipe Python asli
                try:
                    nilai = nilai.item()
                except (ValueError, AttributeError):
                    pass
            if isinstance(nilai, float) and pd.isna(nilai):
                nilai = None
            elif hasattr(nilai, "to_pydatetime"):
                nilai = nilai.to_pydatetime()
            sel = ws.cell(row=baris, column=j, value=nilai)
            sel.border = border
            if i % 2 == 1:
                sel.fill = PatternFill("solid", fgColor=ABU_BARIS)
            if isinstance(nilai, (int, float)):
                sel.number_format = _format_kolom(kolom[j - 1], df[kolom[j - 1]])
                sel.alignment = Alignment(horizontal="right")
            elif isinstance(nilai, datetime):
                sel.number_format = "DD/MM/YYYY"
                sel.alignment = Alignment(horizontal="center")
            else:
                sel.alignment = Alignment(horizontal="left", vertical="top")
        baris += 1

    for j, nama in enumerate(kolom, start=1):
        isi = df[nama].head(300)
        lebar = max([len(str(nama))] + [len(str(t)) for t in isi])
        ws.column_dimensions[get_column_letter(j)].width = min(max(lebar + 2, 10), 48)

    if pakai_filter:
        ws.auto_filter.ref = (
            f"A{header}:{get_column_letter(len(kolom))}{baris - 1}"
        )
    ws.freeze_panes = ws.cell(row=header + 1, column=1)


def _saring(df: pd.DataFrame, kolom: str, mulai, selesai) -> pd.DataFrame:
    if df.empty or kolom not in df.columns:
        return df
    seri = pd.to_datetime(df[kolom])
    if mulai is not None:
        df = df[seri >= pd.Timestamp(mulai)]
        seri = pd.to_datetime(df[kolom])
    if selesai is not None:
        df = df[seri <= pd.Timestamp(selesai)]
    return df


def kumpulkan_data(mulai, selesai, bagian: list[str] | None = None) -> dict[str, pd.DataFrame]:
    """Kumpulkan seluruh tabel laporan, sudah disaring periode."""
    terima = _saring(calc.penerimaan(), "tanggal", mulai, selesai)
    batch = _saring(calc.batch_produksi(), "tanggal_mulai", mulai, selesai)
    hasil = _saring(calc.hasil_produksi(), "tanggal", mulai, selesai)

    pengeluaran = calc.db.query(
        """
        SELECT p.id_detail, p.no_surat_jalan, p.id_batch, p.kode_bahan, b.nama_bahan,
               b.satuan, p.id_penerimaan_lot, i.tanggal AS tanggal_lot, p.qty_keluar
        FROM pengeluaran_bahan p
        LEFT JOIN master_bahan b USING (kode_bahan)
        LEFT JOIN penerimaan_bahan i ON i.id_penerimaan = p.id_penerimaan_lot
        ORDER BY p.id_detail
        """
    )
    pengeluaran = pengeluaran[pengeluaran["id_batch"].isin(batch["id_batch"])]

    waste = calc.waste_batch()
    waste = waste[waste["id_batch"].isin(batch["id_batch"])]

    surat_jalan = calc.db.query("SELECT * FROM surat_jalan ORDER BY no_surat_jalan")
    surat_jalan = _saring(surat_jalan, "tanggal", mulai, selesai)

    rekap = calc.rekap_bulanan()
    if not rekap.empty:
        rekap = _saring(rekap, "bulan", mulai, selesai)

    data = {
        "Penerimaan bahan": terima[
            ["id_penerimaan", "tanggal", "no_surat_jalan_pemasok", "id_pemasok",
             "nama_pemasok", "nama_bahan", "satuan", "grade", "qty_dikirim",
             "qty_ditolak", "qty_diterima", "suhu_C", "hasil_inspeksi", "alasan_tolak",
             "harga_satuan", "total_nilai_Rp", "petugas_gudang_bahan"]
        ],
        "Pengeluaran bahan": pengeluaran,
        "Batch produksi": batch[
            ["id_batch", "tanggal_mulai", "kode_produk", "nama_produk", "target_pack",
             "penanggung_jawab_produksi", "status", "qty_diproduksi", "qty_reject",
             "pack_diterima", "capaian_persen"]
        ],
        "Kebutuhan & waste": waste[
            ["id_batch", "tanggal_mulai", "kode_produk", "id_kebutuhan", "nama_bahan",
             "satuan", "rencana_qty", "qty_keluar_gudang", "qty_waste",
             "qty_sisa_kembali", "qty_terpakai", "waste_standar", "waste_persen",
             "status_waste"]
        ],
        "Hasil produksi": hasil[
            ["id_hasil", "no_surat_jalan", "id_batch", "tanggal", "nama_produk",
             "qty_diproduksi", "qty_reject", "qty_diserahkan",
             "qty_diterima_gudang_jadi", "selisih_serah_terima", "tgl_kedaluwarsa",
             "lokasi_simpan", "petugas_gudang_jadi"]
        ],
        "Surat jalan": surat_jalan,
        "Rekap bulanan": rekap,
        "Stok bahan baku": calc.stok_bahan()[
            ["kode_bahan", "nama_bahan", "satuan", "total_masuk", "total_keluar",
             "sisa_kembali_dari_produksi", "stok_akhir", "stok_minimum", "status_stok"]
        ],
        "Stok produk jadi": calc.stok_produk_jadi(),
        "Master pemasok": calc.master_pemasok(),
        "Master bahan": calc.master_bahan(),
        "Master produk": calc.master_produk(),
        "Standar pemasok": calc.pemasok_bahan_standar(),
        "Kebutuhan per 100 pack": calc.kebutuhan_bahan(),
    }
    if bagian is not None:
        data = {k: v for k, v in data.items() if k in bagian}
    return data


def indikator(mulai, selesai) -> list[tuple[str, object]]:
    terima = _saring(calc.penerimaan(), "tanggal", mulai, selesai)
    batch = _saring(calc.batch_produksi(), "tanggal_mulai", mulai, selesai)
    hasil = _saring(calc.hasil_produksi(), "tanggal", mulai, selesai)
    stok = calc.stok_bahan()
    waste = _saring(calc.waste_batch(), "tanggal_mulai", mulai, selesai)
    waste = waste[~waste["belum_diisi"]]
    keluar_ikan = float(waste.loc[waste["kode_bahan"] == "BB-01", "qty_keluar_gudang"].sum())
    waste_ikan = (
        float(waste.loc[waste["kode_bahan"] == "BB-01", "qty_waste"].sum()) / keluar_ikan
        if keluar_ikan
        else 0.0
    )
    produksi = float(hasil["qty_diproduksi"].sum()) if not hasil.empty else 0.0
    reject = float(hasil["qty_reject"].sum()) if not hasil.empty else 0.0
    diterima = float(hasil["qty_diterima_gudang_jadi"].sum()) if not hasil.empty else 0.0

    return [
        ("Jumlah penerimaan bahan baku", int(len(terima))),
        ("Nilai pengadaan bahan baku (Rp)", float(terima["total_nilai_Rp"].sum()) if not terima.empty else 0.0),
        ("Penerimaan dengan bahan ditolak", int((terima["qty_ditolak"] > 0).sum()) if not terima.empty else 0),
        ("Ikan tenggiri diterima (kg)", float(terima.loc[terima["kode_bahan"] == "BB-01", "qty_diterima"].sum()) if not terima.empty else 0.0),
        ("Jumlah batch produksi", int(len(batch))),
        ("Batch selesai", int((batch["status"] == "Selesai").sum()) if not batch.empty else 0),
        ("Total pack diproduksi", produksi),
        ("Total pack reject", reject),
        ("Persentase reject", reject / produksi if produksi else 0.0),
        ("Pack diterima gudang jadi", diterima),
        ("Selisih serah terima (pack)", float(hasil["selisih_serah_terima"].sum()) if not hasil.empty else 0.0),
        ("Waste ikan rata-rata", waste_ikan),
        ("Bahan di bawah stok minimum", int((stok["status_stok"] == "Di bawah minimum").sum())),
    ]


def buat_excel(mulai=None, selesai=None, bagian: list[str] | None = None) -> bytes:
    """Bangun file Excel multi-sheet dan kembalikan isinya sebagai bytes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    data = kumpulkan_data(mulai, selesai, bagian)
    indikator_laporan = indikator(mulai, selesai)

    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan"
    ws.sheet_view.showGridLines = False

    ws["A1"] = "LAPORAN PENGADAAN BAHAN BAKU & PRODUKSI"
    ws["A1"].font = Font(bold=True, size=16, color=HIJAU_TUA)
    ws["A2"] = "Pengolahan ikan tenggiri — pempek & otak-otak"
    ws["A2"].font = Font(size=11, color="4B5563")

    periode = (
        f"Periode: {pd.Timestamp(mulai).strftime('%d/%m/%Y')} – "
        f"{pd.Timestamp(selesai).strftime('%d/%m/%Y')}"
        if mulai and selesai
        else "Periode: seluruh data"
    )
    ws["A3"] = periode
    ws["A4"] = f"Dibuat: {datetime.now().strftime('%d/%m/%Y %H:%M')} · data simulasi PBL"
    for sel in ("A3", "A4"):
        ws[sel].font = Font(size=10, color="6B7280")

    tabel = pd.DataFrame(indikator_laporan, columns=["Indikator", "Nilai"])
    tabel["Nilai"] = tabel["Nilai"].map(
        lambda v: round(v, 4) if isinstance(v, float) else v
    )
    _tulis_tabel(ws, tabel, mulai_baris=6, pakai_filter=False)

    for nama_kolom, lebar in (("A", 42), ("B", 22)):
        ws.column_dimensions[nama_kolom].width = lebar
    for i in range(7, 7 + len(tabel)):
        sel = ws.cell(row=i, column=2)
        nama = ws.cell(row=i, column=1).value or ""
        if "(Rp)" in nama:
            sel.number_format = "#,##0"
        elif "rata-rata" in nama or "Persentase" in nama:
            sel.number_format = "0.00%"
        elif isinstance(sel.value, float):
            sel.number_format = "#,##0.00"

    for nama, df in data.items():
        judul_lembar = nama[:31]
        lembar = wb.create_sheet(judul_lembar)
        lembar.sheet_view.showGridLines = False
        _tulis_tabel(lembar, df, judul=nama)

    # Warna tab agar mudah dinavigasi
    for lembar in wb.worksheets:
        lembar.sheet_properties.tabColor = HIJAU_TUA if lembar.title == "Ringkasan" else "7EA88A"

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def nama_berkas(mulai=None, selesai=None) -> str:
    if mulai and selesai:
        return (
            f"Laporan_Pengadaan_{pd.Timestamp(mulai):%Y%m%d}-"
            f"{pd.Timestamp(selesai):%Y%m%d}.xlsx"
        )
    return f"Laporan_Pengadaan_{datetime.now():%Y%m%d}.xlsx"
