"""Logika bisnis: semua angka turunan dihitung di sini.

Mengikuti aturan yang tertanam pada file Excel:
- qty_diterima = qty_dikirim - qty_ditolak ; total_nilai = qty_diterima * harga
- rencana kebutuhan = qty_per_100_pack * target_pack / 100
- waste_persen = qty_waste / qty_keluar ; "Melebihi standar" bila > standar + 2 poin %
- stok bahan = total masuk - total keluar + sisa kembali dari produksi
- kedaluwarsa produk = tanggal produksi + masa_simpan_hari
"""

from __future__ import annotations

import pandas as pd

from core import db

TOLERANSI_WASTE = 0.02  # poin persentase, sama dengan rumus Excel
BATAS_SIMPAN_IKAN_HARI = 4
AMBANG_SELISIH = 1  # pack, di atas ini dianggap "ada selisih"


# ---------------------------------------------------------------------------
# Master
# ---------------------------------------------------------------------------


def master_pemasok() -> pd.DataFrame:
    return db.query("SELECT * FROM master_pemasok ORDER BY id_pemasok")


def master_bahan() -> pd.DataFrame:
    return db.query("SELECT * FROM master_bahan ORDER BY kode_bahan")


def master_produk() -> pd.DataFrame:
    return db.query("SELECT * FROM master_produk ORDER BY kode_produk")


def pemasok_bahan_standar() -> pd.DataFrame:
    return db.query(
        """
        SELECT s.*, p.nama_pemasok, p.jenis_usaha, b.nama_bahan, b.satuan
        FROM pemasok_bahan_standar s
        LEFT JOIN master_pemasok p USING (id_pemasok)
        LEFT JOIN master_bahan b USING (kode_bahan)
        ORDER BY s.id_pemasok_bahan
        """
    )


def kebutuhan_bahan() -> pd.DataFrame:
    return db.query(
        """
        SELECT k.*, b.nama_bahan, b.satuan, pr.nama_produk
        FROM kebutuhan_bahan k
        LEFT JOIN master_bahan b USING (kode_bahan)
        LEFT JOIN master_produk pr USING (kode_produk)
        ORDER BY k.kode_produk, k.id_kebutuhan
        """
    )


# ---------------------------------------------------------------------------
# Penerimaan
# ---------------------------------------------------------------------------


def penerimaan() -> pd.DataFrame:
    df = db.query(
        """
        SELECT p.*, m.nama_pemasok, m.jenis_usaha, b.nama_bahan, b.satuan, b.kategori,
               s.harga_acuan_per_satuan, s.suhu_maks_C, s.grade_standar
        FROM penerimaan_bahan p
        LEFT JOIN master_pemasok m USING (id_pemasok)
        LEFT JOIN master_bahan b USING (kode_bahan)
        LEFT JOIN pemasok_bahan_standar s
               ON s.id_pemasok = p.id_pemasok AND s.kode_bahan = p.kode_bahan
        ORDER BY p.tanggal, p.id_penerimaan
        """
    )
    if df.empty:
        return df

    df["tanggal"] = pd.to_datetime(df["tanggal"])
    df["qty_diterima"] = df["qty_dikirim"] - df["qty_ditolak"]
    df["total_nilai_Rp"] = df["qty_diterima"] * df["harga_satuan"]
    df["reject_persen"] = (df["qty_ditolak"] / df["qty_dikirim"]).fillna(0)

    # Dua jenis penyimpangan yang sengaja muncul di data dummy.
    df["suhu_melebihi"] = df["suhu_C"].notna() & (
        df["suhu_C"] > df["suhu_maks_C"].fillna(99)
    )
    df["harga_deviasi"] = df["harga_satuan"] / df["harga_acuan_per_satuan"] - 1
    df["harga_menyimpang"] = df["harga_deviasi"].abs() > 0.10

    def _catatan(row) -> str:
        pesan = []
        if row["suhu_melebihi"]:
            pesan.append(f"suhu {row['suhu_C']:.1f}°C di atas batas {row['suhu_maks_C']:.0f}°C")
        if row["harga_menyimpang"]:
            pesan.append(f"harga {row['harga_deviasi']:+.1%} dari acuan")
        if row["qty_ditolak"] > 0:
            pesan.append("ada bahan ditolak")
        return "; ".join(pesan) or "-"

    df["catatan_sistem"] = df.apply(_catatan, axis=1)
    return df


def lot_bahan() -> pd.DataFrame:
    """Sisa tiap lot penerimaan (untuk alokasi FIFO)."""
    lot = db.query(
        """
        SELECT p.id_penerimaan, p.tanggal, p.kode_bahan, b.nama_bahan, b.satuan,
               p.id_pemasok, m.nama_pemasok, p.qty_diterima
        FROM (SELECT id_penerimaan, MIN(tanggal) AS tanggal, kode_bahan, id_pemasok,
                     SUM(qty_dikirim - qty_ditolak) AS qty_diterima
              FROM penerimaan_bahan GROUP BY id_penerimaan) p
        LEFT JOIN master_bahan b USING (kode_bahan)
        LEFT JOIN master_pemasok m USING (id_pemasok)
        ORDER BY p.tanggal, p.id_penerimaan
        """
    )
    keluar = db.query(
        "SELECT id_penerimaan_lot, SUM(qty_keluar) AS keluar FROM pengeluaran_bahan "
        "GROUP BY id_penerimaan_lot"
    )
    lot["tanggal"] = pd.to_datetime(lot["tanggal"])
    lot = lot.merge(keluar, left_on="id_penerimaan", right_on="id_penerimaan_lot", how="left")
    lot["qty_keluar"] = lot["keluar"].fillna(0)
    lot["sisa"] = lot["qty_diterima"] - lot["qty_keluar"]
    return lot.drop(columns=["keluar", "id_penerimaan_lot"])


# ---------------------------------------------------------------------------
# Stok bahan baku
# ---------------------------------------------------------------------------


def stok_bahan() -> pd.DataFrame:
    df = db.query(
        """
        SELECT b.kode_bahan, b.nama_bahan, b.satuan, b.stok_minimum, b.lokasi_simpan,
               COALESCE(i.masuk, 0)  AS total_masuk,
               COALESCE(o.keluar, 0) AS total_keluar,
               COALESCE(k.sisa, 0)   AS sisa_kembali_dari_produksi
        FROM master_bahan b
        LEFT JOIN (SELECT kode_bahan, SUM(qty_dikirim - qty_ditolak) AS masuk
                   FROM penerimaan_bahan GROUP BY kode_bahan) i USING (kode_bahan)
        LEFT JOIN (SELECT kode_bahan, SUM(qty_keluar) AS keluar
                   FROM pengeluaran_bahan GROUP BY kode_bahan) o USING (kode_bahan)
        LEFT JOIN (SELECT kb.kode_bahan, SUM(w.qty_sisa_kembali) AS sisa
                   FROM kebutuhan_waste_batch w
                   JOIN kebutuhan_bahan kb USING (id_kebutuhan)
                   GROUP BY kb.kode_bahan) k USING (kode_bahan)
        ORDER BY b.kode_bahan
        """
    )
    df["stok_akhir"] = df["total_masuk"] - df["total_keluar"] + df["sisa_kembali_dari_produksi"]
    df["status_stok"] = (df["stok_akhir"] < df["stok_minimum"]).map(
        {True: "Di bawah minimum", False: "Aman"}
    )
    df["persen_dari_minimum"] = (df["stok_akhir"] / df["stok_minimum"]).replace(
        [float("inf")], 0
    )
    return df


# ---------------------------------------------------------------------------
# Produksi
# ---------------------------------------------------------------------------


def batch_produksi() -> pd.DataFrame:
    df = db.query(
        """
        SELECT bp.*, p.nama_produk, p.satuan, p.masa_simpan_hari
        FROM batch_produksi bp
        LEFT JOIN master_produk p USING (kode_produk)
        ORDER BY bp.id_batch
        """
    )
    df["tanggal_mulai"] = pd.to_datetime(df["tanggal_mulai"])
    hasil = db.query(
        """
        SELECT id_batch, SUM(qty_diproduksi) AS qty_diproduksi, SUM(qty_reject) AS qty_reject,
               SUM(qty_diterima_gudang_jadi) AS pack_diterima
        FROM hasil_produksi GROUP BY id_batch
        """
    )
    df = df.merge(hasil, on="id_batch", how="left")
    for kolom in ("qty_diproduksi", "qty_reject", "pack_diterima"):
        df[kolom] = df[kolom].fillna(0)
    df["capaian_persen"] = (df["pack_diterima"] / df["target_pack"]).fillna(0)
    df["reject_persen"] = (
        df["qty_reject"] / df["qty_diproduksi"].where(df["qty_diproduksi"] > 0)
    ).fillna(0)
    return df


def waste_batch() -> pd.DataFrame:
    """Rencana vs keluar vs waste/sisa untuk setiap kebutuhan tiap batch."""
    df = db.query(
        """
        SELECT w.id_batch, w.id_kebutuhan, kb.kode_bahan, kb.qty_per_100_pack,
               kb.waste_standar, b.nama_bahan, b.satuan,
               bp.target_pack, bp.kode_produk, bp.tanggal_mulai,
               w.qty_waste, w.qty_sisa_kembali,
               COALESCE(p.keluar, 0) AS qty_keluar_gudang
        FROM kebutuhan_waste_batch w
        LEFT JOIN kebutuhan_bahan kb USING (id_kebutuhan)
        LEFT JOIN master_bahan b ON b.kode_bahan = kb.kode_bahan
        LEFT JOIN batch_produksi bp USING (id_batch)
        LEFT JOIN (SELECT id_batch, kode_bahan, SUM(qty_keluar) AS keluar
                   FROM pengeluaran_bahan GROUP BY id_batch, kode_bahan) p
               ON p.id_batch = w.id_batch AND p.kode_bahan = kb.kode_bahan
        ORDER BY w.id_batch, w.id_kebutuhan
        """
    )
    df["tanggal_mulai"] = pd.to_datetime(df["tanggal_mulai"])
    df["rencana_qty"] = df["qty_per_100_pack"] * df["target_pack"] / 100
    df["qty_waste"] = df["qty_waste"].astype(float)
    df["qty_sisa_kembali"] = df["qty_sisa_kembali"].astype(float)
    df["belum_diisi"] = df["qty_waste"].isna()
    df["qty_terpakai"] = df["qty_keluar_gudang"] - df["qty_waste"] - df["qty_sisa_kembali"]
    df["waste_persen"] = df["qty_waste"] / df["qty_keluar_gudang"].where(
        df["qty_keluar_gudang"] > 0
    )
    df["status_waste"] = "Wajar"
    df.loc[df["belum_diisi"], "status_waste"] = "Belum diisi"
    df.loc[
        df["waste_persen"] > df["waste_standar"] + TOLERANSI_WASTE, "status_waste"
    ] = "Melebihi standar"
    return df


def waste_ikan_rata_rata() -> float:
    """Rata-rata tertimbang waste ikan (total waste ÷ total bahan keluar).

    Sheet `ringkasan` pada file Excel memakai cara ini (0,6005), bukan rata-rata
    persen per batch (0,6015).
    """
    w = waste_batch()
    ikan = w[(w["kode_bahan"] == "BB-01") & (~w["belum_diisi"])]
    keluar = float(ikan["qty_keluar_gudang"].sum())
    return float(ikan["qty_waste"].sum()) / keluar if keluar else 0.0


def kebutuhan_rencana(kode_produk: str, target_pack: float) -> pd.DataFrame:
    """Rencana kebutuhan bahan untuk satu batch baru."""
    kb = kebutuhan_bahan()
    kb = kb[kb["kode_produk"] == kode_produk].copy()
    kb["rencana_qty"] = kb["qty_per_100_pack"] * target_pack / 100
    stok = stok_bahan().set_index("kode_bahan")
    kb["stok_tersedia"] = kb["kode_bahan"].map(stok["stok_akhir"]).fillna(0)
    kb["cukup"] = kb["stok_tersedia"] >= kb["rencana_qty"]
    return kb


# ---------------------------------------------------------------------------
# Hasil produksi & gudang jadi
# ---------------------------------------------------------------------------


def hasil_produksi() -> pd.DataFrame:
    df = db.query(
        """
        SELECT h.*, bp.kode_produk, p.nama_produk, p.masa_simpan_hari, p.lokasi_simpan,
               sj.status_terima
        FROM hasil_produksi h
        LEFT JOIN batch_produksi bp USING (id_batch)
        LEFT JOIN master_produk p ON p.kode_produk = bp.kode_produk
        LEFT JOIN surat_jalan sj USING (no_surat_jalan)
        ORDER BY h.tanggal, h.id_hasil
        """
    )
    if df.empty:
        return df
    df["tanggal"] = pd.to_datetime(df["tanggal"])
    df["qty_diserahkan"] = df["qty_diproduksi"] - df["qty_reject"]
    df["selisih_serah_terima"] = df["qty_diserahkan"] - df["qty_diterima_gudang_jadi"]
    df["tgl_kedaluwarsa"] = df["tanggal"] + pd.to_timedelta(df["masa_simpan_hari"], unit="D")
    df["sisa_hari"] = (df["tgl_kedaluwarsa"] - pd.Timestamp.today().normalize()).dt.days
    df["reject_persen"] = (
        df["qty_reject"] / df["qty_diproduksi"].where(df["qty_diproduksi"] > 0)
    ).fillna(0)
    return df


def stok_produk_jadi() -> pd.DataFrame:
    df = db.query(
        """
        SELECT p.kode_produk, p.nama_produk, p.masa_simpan_hari, p.lokasi_simpan,
               COUNT(h.id_hasil)                  AS jumlah_batch_selesai,
               COALESCE(SUM(h.qty_diproduksi), 0) AS total_diproduksi,
               COALESCE(SUM(h.qty_reject), 0)     AS total_reject,
               COALESCE(SUM(h.qty_diterima_gudang_jadi), 0) AS stok_gudang_jadi
        FROM master_produk p
        LEFT JOIN batch_produksi bp USING (kode_produk)
        LEFT JOIN hasil_produksi h USING (id_batch)
        GROUP BY p.kode_produk, p.nama_produk, p.masa_simpan_hari, p.lokasi_simpan
        ORDER BY p.kode_produk
        """
    )
    df["reject_persen"] = (
        df["total_reject"] / df["total_diproduksi"].where(df["total_diproduksi"] > 0)
    ).fillna(0)
    return df


# ---------------------------------------------------------------------------
# Rekap & ringkasan dashboard
# ---------------------------------------------------------------------------


def rekap_bulanan() -> pd.DataFrame:
    terima = penerimaan()
    batch = batch_produksi()
    hasil = hasil_produksi()

    if terima.empty or batch.empty:
        return pd.DataFrame()

    terima["bulan"] = terima["tanggal"].dt.to_period("M").dt.to_timestamp()
    batch["bulan"] = batch["tanggal_mulai"].dt.to_period("M").dt.to_timestamp()
    hasil["bulan"] = hasil["tanggal"].dt.to_period("M").dt.to_timestamp()

    a = terima.groupby("bulan").agg(
        jumlah_penerimaan=("id_penerimaan", "count"),
        nilai_pengadaan_Rp=("total_nilai_Rp", "sum"),
    )
    ikan = (
        terima[terima["kode_bahan"] == "BB-01"]
        .groupby("bulan")["qty_diterima"]
        .sum()
        .rename("ikan_diterima_kg")
    )
    a = a.join(ikan, how="outer").fillna({"ikan_diterima_kg": 0})
    b = batch.groupby("bulan").size().rename("jumlah_batch")
    h = hasil.groupby("bulan").agg(
        pack_reject=("qty_reject", "sum"),
        pack_diterima_gudang_jadi=("qty_diterima_gudang_jadi", "sum"),
    )
    produk = (
        hasil.pivot_table(
            index="bulan", columns="kode_produk", values="qty_diproduksi",
            aggfunc="sum", fill_value=0,
        )
        .rename(columns={"PR-01": "pack_kapal_selam", "PR-02": "pack_lenjer", "PR-03": "pack_otak_otak"})
    )
    rekap = a.join(b, how="outer").join(h, how="outer").join(produk, how="outer").fillna(0)
    return rekap.reset_index().sort_values("bulan")


def ringkasan() -> dict:
    terima = penerimaan()
    batch = batch_produksi()
    hasil = hasil_produksi()
    stok = stok_bahan()
    waste = waste_batch()
    surat_jalan = db.query("SELECT * FROM surat_jalan")

    total_diproduksi = float(hasil["qty_diproduksi"].sum()) if not hasil.empty else 0.0
    total_reject = float(hasil["qty_reject"].sum()) if not hasil.empty else 0.0

    return {
        "jumlah_penerimaan": int(len(terima)),
        "nilai_pengadaan": float(terima["total_nilai_Rp"].sum()) if not terima.empty else 0.0,
        "penerimaan_ada_tolak": int((terima["qty_ditolak"] > 0).sum()) if not terima.empty else 0,
        "ikan_diterima_kg": float(
            terima.loc[terima["kode_bahan"] == "BB-01", "qty_diterima"].sum()
        ) if not terima.empty else 0.0,
        "jumlah_batch": int(len(batch)),
        "batch_selesai": int((batch["status"] == "Selesai").sum()) if not batch.empty else 0,
        "surat_jalan": int(len(surat_jalan)),
        "waste_ikan_rata_rata": waste_ikan_rata_rata(),
        "waste_melebihi_standar": int((waste["status_waste"] == "Melebihi standar").sum()),
        "waste_belum_diisi": int((waste["status_waste"] == "Belum diisi").sum()),
        "total_diproduksi": total_diproduksi,
        "total_reject": total_reject,
        "reject_persen": total_reject / total_diproduksi if total_diproduksi else 0.0,
        "stok_produk_jadi": float(
            hasil["qty_diterima_gudang_jadi"].sum()
        ) if not hasil.empty else 0.0,
        "selisih_serah_terima": int((hasil["selisih_serah_terima"] != 0).sum()) if not hasil.empty else 0,
        "bahan_di_bawah_minimum": int((stok["status_stok"] == "Di bawah minimum").sum()),
    }
