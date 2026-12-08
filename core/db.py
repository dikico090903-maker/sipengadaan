"""Lapisan database untuk prototipe aplikasi pengadaan bahan baku.

Data awal diimpor sekali dari file Excel dummy ke SQLite (data/pengadaan.db).
Setelah itu seluruh perubahan dari aplikasi disimpan di SQLite, sehingga
input petugas langsung tercermin pada stok, waste, dan dashboard.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = Path(os.environ.get("SIPENGADAAN_DB", DATA_DIR / "pengadaan.db"))

# File Excel sumber ikut dalam folder aplikasi, sehingga bisa dijalankan di laptop
# mana pun tanpa mengatur ulang lokasi file.
SUMBER_KANDIDAT = [DATA_DIR / "sumber_data.xlsx"]

# Kolom yang disimpan. Kolom turunan (nama_*, qty_diterima, waste_persen,
# stok, status_*) TIDAK disimpan supaya tidak pernah basi: dihitung ulang
# setiap kali dibaca (lihat core/calc.py).
SPESIFIKASI: dict[str, list[str]] = {
    "master_pemasok": [
        "id_pemasok", "nama_pemasok", "jenis_usaha", "alamat", "kontak",
        "bahan_baku_dipasok", "status",
    ],
    "master_bahan": [
        "kode_bahan", "nama_bahan", "kategori", "satuan", "stok_minimum", "lokasi_simpan",
    ],
    "pemasok_bahan_standar": [
        "id_pemasok_bahan", "id_pemasok", "kode_bahan", "grade_standar", "suhu_maks_C",
        "standar_kualitas_disepakati", "toleransi_reject", "harga_acuan_per_satuan",
    ],
    "master_produk": [
        "kode_produk", "nama_produk", "satuan", "masa_simpan_hari", "lokasi_simpan",
    ],
    "kebutuhan_bahan": [
        "id_kebutuhan", "kode_produk", "kode_bahan", "qty_per_100_pack",
        "waste_standar", "bahan_pengganti", "catatan",
    ],
    "penerimaan_bahan": [
        "id_penerimaan", "tanggal", "no_surat_jalan_pemasok", "id_pemasok", "kode_bahan",
        "grade", "qty_dikirim", "qty_ditolak", "suhu_C", "hasil_inspeksi",
        "alasan_tolak", "harga_satuan", "petugas_gudang_bahan",
    ],
    "batch_produksi": [
        "id_batch", "tanggal_mulai", "kode_produk", "target_pack",
        "penanggung_jawab_produksi", "status",
    ],
    "surat_jalan": [
        "no_surat_jalan", "tanggal", "jenis", "id_batch", "asal", "tujuan",
        "pengirim", "penerima", "status_terima",
    ],
    "pengeluaran_bahan": [
        "id_detail", "no_surat_jalan", "id_batch", "kode_bahan",
        "id_penerimaan_lot", "qty_keluar",
    ],
    "kebutuhan_waste_batch": [
        "id_batch", "id_kebutuhan", "qty_waste", "qty_sisa_kembali",
    ],
    "hasil_produksi": [
        "id_hasil", "no_surat_jalan", "id_batch", "tanggal", "qty_diproduksi",
        "qty_reject", "qty_diterima_gudang_jadi", "petugas_gudang_jadi",
    ],
}

KOLOM_ANGKA = {
    "stok_minimum", "suhu_maks_C", "toleransi_reject", "harga_acuan_per_satuan",
    "qty_per_100_pack", "waste_standar", "qty_dikirim", "qty_ditolak", "suhu_C",
    "harga_satuan", "target_pack", "qty_keluar", "qty_waste", "qty_sisa_kembali",
    "qty_diproduksi", "qty_reject", "qty_diterima_gudang_jadi", "masa_simpan_hari",
}

KOLOM_TANGGAL = {"tanggal", "tanggal_mulai"}

PRIMARY_KEY = {
    "master_pemasok": "id_pemasok",
    "master_bahan": "kode_bahan",
    "pemasok_bahan_standar": "id_pemasok_bahan",
    "master_produk": "kode_produk",
    "kebutuhan_bahan": "id_kebutuhan",
    "penerimaan_bahan": "id_penerimaan",
    "batch_produksi": "id_batch",
    "surat_jalan": "no_surat_jalan",
    "pengeluaran_bahan": "id_detail",
    "kebutuhan_waste_batch": ("id_batch", "id_kebutuhan"),
    "hasil_produksi": "id_hasil",
}


# ---------------------------------------------------------------------------
# Koneksi
# ---------------------------------------------------------------------------


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query(sql: str, params: tuple | list = ()) -> pd.DataFrame:
    """Jalankan SELECT dan kembalikan DataFrame."""
    with closing(_connect()) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def execute(sql: str, params: tuple | list = ()) -> None:
    """Jalankan INSERT/UPDATE/DELETE."""
    with closing(_connect()) as conn:
        conn.execute(sql, params)
        conn.commit()


def executemany(sql: str, rows: list[tuple]) -> None:
    with closing(_connect()) as conn:
        conn.executemany(sql, rows)
        conn.commit()


def scalar(sql: str, params: tuple | list = ()) -> float | int | None:
    with closing(_connect()) as conn:
        row = conn.execute(sql, params).fetchone()
        return None if row is None else row[0]


# ---------------------------------------------------------------------------
# Inisialisasi & seeding
# ---------------------------------------------------------------------------


def _tipe(kolom: str) -> str:
    if kolom in KOLOM_TANGGAL:
        return "TEXT"
    return "REAL" if kolom in KOLOM_ANGKA else "TEXT"


def _buat_tabel(conn: sqlite3.Connection) -> None:
    for tabel, kolom in SPESIFIKASI.items():
        pk = PRIMARY_KEY[tabel]
        pk_sql = (
            f"PRIMARY KEY ({', '.join(pk)})" if isinstance(pk, tuple) else f"PRIMARY KEY ({pk})"
        )
        defs = ", ".join(f"{k} {_tipe(k)}" for k in kolom)
        conn.execute(f"CREATE TABLE IF NOT EXISTS {tabel} ({defs}, {pk_sql})")


def _sumber_excel() -> Path | None:
    for kandidat in SUMBER_KANDIDAT:
        if kandidat.exists():
            return kandidat
    return None


def _normalisasi_sel(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _impor_excel(conn: sqlite3.Connection, path: Path, timpa: bool = False) -> None:
    """Salin isi sheet ke tabel. Bila timpa=False, tabel yang sudah berisi dilewati."""
    sheets = pd.read_excel(path, sheet_name=None, engine="openpyxl")
    _buat_tabel(conn)
    for tabel, kolom in SPESIFIKASI.items():
        if not timpa:
            sudah = conn.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
            if sudah:
                continue
        df = sheets[tabel]
        df = df[[k for k in kolom if k in df.columns]]
        baris = [
            tuple(_normalisasi_sel(v) for v in rec)
            for rec in df.itertuples(index=False, name=None)
        ]
        placeholders = ", ".join("?" for _ in kolom)
        conn.executemany(
            f"INSERT OR REPLACE INTO {tabel} ({', '.join(kolom)}) VALUES ({placeholders})",
            baris,
        )
    conn.commit()


def seed_dari_excel(path: Path | None = None) -> None:
    """Impor sheet Excel sekali saja. Tabel yang sudah ada tidak ditimpa."""
    path = path or _sumber_excel()
    if path is None or not path.exists():
        raise FileNotFoundError(
            "File sumber tidak ditemukan. Letakkan Excel dummy di data/sumber_data.xlsx."
        )
    with closing(_connect()) as conn:
        _impor_excel(conn, path)


def siapkan_database() -> None:
    """Pastikan database ada dan terisi."""
    if not DB_PATH.exists():
        seed_dari_excel()
        return
    with closing(_connect()) as conn:
        _buat_tabel(conn)
        kosong = conn.execute("SELECT COUNT(*) FROM penerimaan_bahan").fetchone()[0] == 0
    if kosong:
        seed_dari_excel()


def reset_ke_data_awal() -> None:
    """Hapus semua perubahan dan impor ulang dari Excel.

    Baris dikosongkan, bukan file database dihapus, agar tetap aman di Windows
    ketika file sedang dipakai proses lain.
    """
    path = _sumber_excel()
    if path is None:
        raise FileNotFoundError("File Excel sumber tidak ditemukan.")
    with closing(_connect()) as conn:
        _buat_tabel(conn)
        for tabel in SPESIFIKASI:
            conn.execute(f"DELETE FROM {tabel}")
        conn.commit()
        _impor_excel(conn, path, timpa=True)
