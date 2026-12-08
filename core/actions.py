"""Aksi tulis: penerimaan, batch produksi, waste, dan hasil produksi."""

from __future__ import annotations

import re

import pandas as pd

from core import calc, db

TOLERANSI_QTY = 1e-6


def _nomor_berikut(prefix: str, tabel: str, kolom: str, lebar: int = 3) -> int:
    df = db.query(f"SELECT {kolom} AS kode FROM {tabel}")
    nilai = df["kode"].astype(str)
    nilai = nilai[nilai.str.startswith(prefix)]  # SJ-GBB dan SJ-PRD bernomor sendiri
    nomor = [int(m.group(1)) for teks in nilai if (m := re.search(r"(\d+)$", teks))]
    return max(nomor, default=0) + 1


def _id_baru(prefix: str, tabel: str, kolom: str, lebar: int = 3) -> str:
    return f"{prefix}{_nomor_berikut(prefix, tabel, kolom, lebar):0{lebar}d}"


# ---------------------------------------------------------------------------
# Penerimaan bahan
# ---------------------------------------------------------------------------


def tambah_penerimaan(
    *,
    tanggal,
    id_pemasok: str,
    kode_bahan: str,
    grade: str,
    qty_dikirim: float,
    qty_ditolak: float,
    suhu_C: float | None,
    alasan_tolak: str,
    harga_satuan: float,
    petugas: str,
) -> str:
    if qty_ditolak > qty_dikirim:
        raise ValueError("Jumlah ditolak tidak boleh melebihi jumlah dikirim.")
    if qty_dikirim <= 0:
        raise ValueError("Jumlah dikirim harus lebih dari nol.")
    if qty_ditolak > 0 and alasan_tolak in ("", "-"):
        raise ValueError("Alasan penolakan wajib diisi bila ada bahan ditolak.")

    id_baru = _id_baru("PB-2026-", "penerimaan_bahan", "id_penerimaan")
    nomor_sj = f"SJ-PS-{id_pemasok.split('-')[1]}-{pd.Timestamp(tanggal).strftime('%d%m')}"
    hasil = "Lulus" if qty_ditolak <= 0 else "Lulus sebagian"

    db.execute(
        """
        INSERT INTO penerimaan_bahan
            (id_penerimaan, tanggal, no_surat_jalan_pemasok, id_pemasok, kode_bahan,
             grade, qty_dikirim, qty_ditolak, suhu_C, hasil_inspeksi, alasan_tolak,
             harga_satuan, petugas_gudang_bahan)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            id_baru, str(tanggal), nomor_sj, id_pemasok, kode_bahan, grade,
            float(qty_dikirim), float(qty_ditolak), suhu_C, hasil,
            alasan_tolak or "-", float(harga_satuan), petugas,
        ),
    )
    return id_baru


# ---------------------------------------------------------------------------
# Alokasi FIFO
# ---------------------------------------------------------------------------


def _alokasi_fifo(kode_bahan: str, qty: float, tanggal) -> list[tuple[str, float]]:
    """Ambil bahan dari lot paling tua (FIFO). Ikan dibatasi maksimal 4 hari."""
    lot = calc.lot_bahan()
    lot = lot[(lot["kode_bahan"] == kode_bahan) & (lot["sisa"] > TOLERANSI_QTY)]
    lot = lot.sort_values(["tanggal", "id_penerimaan"])

    batas_hari = None
    bahan = calc.master_bahan()
    baris = bahan[bahan["kode_bahan"] == kode_bahan]
    if not baris.empty:
        batas = calc.pemasok_bahan_standar()
        pemilik_suhu = batas[(batas["kode_bahan"] == kode_bahan) & batas["suhu_maks_C"].notna()]
        if not pemilik_suhu.empty:
            batas_hari = calc.BATAS_SIMPAN_IKAN_HARI
    if batas_hari is not None:
        umur = (pd.Timestamp(tanggal) - lot["tanggal"]).dt.days
        lot = lot[umur <= batas_hari]

    alokasi: list[tuple[str, float]] = []
    sisa = float(qty)
    for _, row in lot.iterrows():
        if sisa <= TOLERANSI_QTY:
            break
        ambil = min(sisa, float(row["sisa"]))
        alokasi.append((row["id_penerimaan"], round(ambil, 4)))
        sisa -= ambil
    if sisa > TOLERANSI_QTY:
        raise ValueError(
            f"Stok {kode_bahan} tidak cukup atau lot terlalu lama "
            f"(kurang {sisa:.2f})."
        )
    return alokasi


# ---------------------------------------------------------------------------
# Batch produksi
# ---------------------------------------------------------------------------


def buat_batch(
    *,
    tanggal,
    kode_produk: str,
    target_pack: float,
    penanggung_jawab: str,
    pengirim: str,
    penerima: str,
) -> dict:
    rencana = calc.kebutuhan_rencana(kode_produk, target_pack)
    kurang = rencana[~rencana["cukup"]]
    if not kurang.empty:
        rincian = ", ".join(
            f"{r.nama_bahan} butuh {r.rencana_qty:.2f} tersedia {r.stok_tersedia:.2f}"
            for r in kurang.itertuples()
        )
        raise ValueError(f"Stok bahan baku tidak mencukupi: {rincian}.")

    id_batch = _id_baru("BT-2026-", "batch_produksi", "id_batch")
    no_sj = _id_baru("SJ-GBB-2026-", "surat_jalan", "no_surat_jalan")
    nomor_pk = _nomor_berikut("PK-", "pengeluaran_bahan", "id_detail")

    db.execute(
        """
        INSERT INTO batch_produksi
            (id_batch, tanggal_mulai, kode_produk, target_pack,
             penanggung_jawab_produksi, status)
        VALUES (?, ?, ?, ?, ?, 'Proses')
        """,
        (id_batch, str(tanggal), kode_produk, float(target_pack), penanggung_jawab),
    )
    db.execute(
        """
        INSERT INTO surat_jalan
            (no_surat_jalan, tanggal, jenis, id_batch, asal, tujuan, pengirim, penerima, status_terima)
        VALUES (?, ?, 'Gudang bahan baku ke Produksi', ?, 'Gudang bahan baku', 'Produksi', ?, ?, 'Diterima')
        """,
        (no_sj, str(tanggal), id_batch, pengirim, penerima),
    )

    detail = []
    for row in rencana.itertuples():
        for id_lot, qty in _alokasi_fifo(row.kode_bahan, row.rencana_qty, tanggal):
            detail.append(
                (f"PK-{nomor_pk:03d}", no_sj, id_batch, row.kode_bahan, id_lot, qty)
            )
            nomor_pk += 1
        db.execute(
            """
            INSERT INTO kebutuhan_waste_batch (id_batch, id_kebutuhan, qty_waste, qty_sisa_kembali)
            VALUES (?, ?, NULL, NULL)
            """,
            (id_batch, row.id_kebutuhan),
        )

    db.executemany(
        """
        INSERT INTO pengeluaran_bahan
            (id_detail, no_surat_jalan, id_batch, kode_bahan, id_penerimaan_lot, qty_keluar)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        detail,
    )
    return {"id_batch": id_batch, "no_surat_jalan": no_sj, "rencana": rencana, "detail": detail}


def simpan_waste(id_batch: str, nilai: dict[str, tuple[float | None, float | None]]) -> int:
    """Simpan waste & sisa kembali. nilai: {id_kebutuhan: (waste, sisa)}."""
    jumlah = 0
    for id_kebutuhan, (waste, sisa) in nilai.items():
        db.execute(
            """
            UPDATE kebutuhan_waste_batch SET qty_waste = ?, qty_sisa_kembali = ?
            WHERE id_batch = ? AND id_kebutuhan = ?
            """,
            (waste, sisa, id_batch, id_kebutuhan),
        )
        jumlah += 1
    return jumlah


def selesaikan_batch(
    *,
    id_batch: str,
    tanggal,
    qty_diproduksi: float,
    qty_reject: float,
    qty_diterima_gudang_jadi: float,
    petugas_gudang_jadi: str,
    pengirim: str,
    penerima: str,
) -> dict:
    if qty_reject > qty_diproduksi:
        raise ValueError("Jumlah reject tidak boleh melebihi jumlah diproduksi.")
    if qty_diterima_gudang_jadi > qty_diproduksi - qty_reject:
        raise ValueError(
            "Jumlah diterima gudang jadi tidak boleh melebihi jumlah yang diserahkan."
        )
    batch = db.query("SELECT * FROM batch_produksi WHERE id_batch = ?", (id_batch,))
    if batch.empty:
        raise ValueError(f"Batch {id_batch} tidak ditemukan.")
    if batch.iloc[0]["status"] == "Selesai":
        raise ValueError(f"Batch {id_batch} sudah selesai.")

    id_hasil = _id_baru("HP-2026-", "hasil_produksi", "id_hasil")
    no_sj = _id_baru("SJ-PRD-2026-", "surat_jalan", "no_surat_jalan")
    selisih = (qty_diproduksi - qty_reject) - qty_diterima_gudang_jadi
    status_terima = "Diterima" if abs(selisih) < 0.5 else "Diterima, ada selisih"

    db.execute(
        """
        INSERT INTO hasil_produksi
            (id_hasil, no_surat_jalan, id_batch, tanggal, qty_diproduksi, qty_reject,
             qty_diterima_gudang_jadi, petugas_gudang_jadi)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            id_hasil, no_sj, id_batch, str(tanggal), float(qty_diproduksi),
            float(qty_reject), float(qty_diterima_gudang_jadi), petugas_gudang_jadi,
        ),
    )
    db.execute(
        """
        INSERT INTO surat_jalan
            (no_surat_jalan, tanggal, jenis, id_batch, asal, tujuan, pengirim, penerima, status_terima)
        VALUES (?, ?, 'Produksi ke Gudang jadi', ?, 'Produksi', 'Gudang jadi', ?, ?, ?)
        """,
        (no_sj, str(tanggal), id_batch, pengirim, penerima, status_terima),
    )
    db.execute(
        "UPDATE batch_produksi SET status = 'Selesai' WHERE id_batch = ?", (id_batch,)
    )
    return {"id_hasil": id_hasil, "no_surat_jalan": no_sj, "selisih": selisih}


def reset_data() -> None:
    db.reset_ke_data_awal()
