import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from core import actions, calc, db, ui

st.title("Master data")
st.caption("Referensi pemasok, bahan, produk, dan standar yang dipakai seluruh transaksi.")
ui.tampilkan_flash()

tab_pemasok, tab_bahan, tab_produk, tab_standar, tab_kebutuhan, tab_util = st.tabs(
    ["Pemasok", "Bahan baku", "Produk", "Standar pemasok", "Kebutuhan per 100 pack",
     "Data & utilitas"]
)

with tab_pemasok:
    st.dataframe(
        calc.master_pemasok(),
        hide_index=True,
        column_config={
            "id_pemasok": st.column_config.TextColumn("Kode", pinned=True),
            "nama_pemasok": st.column_config.TextColumn("Nama pemasok"),
            "jenis_usaha": st.column_config.TextColumn("Jenis usaha"),
            "alamat": st.column_config.TextColumn("Alamat"),
            "kontak": st.column_config.TextColumn("Kontak"),
            "bahan_baku_dipasok": st.column_config.TextColumn("Bahan dipasok"),
            "status": st.column_config.TextColumn("Status"),
        },
    )

with tab_bahan:
    st.dataframe(
        calc.master_bahan(),
        hide_index=True,
        column_config={
            "kode_bahan": st.column_config.TextColumn("Kode", pinned=True),
            "nama_bahan": st.column_config.TextColumn("Bahan"),
            "kategori": st.column_config.TextColumn("Kategori"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "stok_minimum": st.column_config.NumberColumn("Stok minimum", format="%.0f"),
            "lokasi_simpan": st.column_config.TextColumn("Lokasi simpan"),
        },
    )

with tab_produk:
    st.dataframe(
        calc.master_produk(),
        hide_index=True,
        column_config={
            "kode_produk": st.column_config.TextColumn("Kode", pinned=True),
            "nama_produk": st.column_config.TextColumn("Produk"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "masa_simpan_hari": st.column_config.NumberColumn("Umur simpan (hari)"),
            "lokasi_simpan": st.column_config.TextColumn("Lokasi simpan"),
        },
    )

with tab_standar:
    st.dataframe(
        calc.pemasok_bahan_standar(),
        hide_index=True,
        height=330,
        column_config={
            "id_pemasok_bahan": st.column_config.TextColumn("ID", pinned=True),
            "id_pemasok": st.column_config.TextColumn("Pemasok"),
            "nama_pemasok": st.column_config.TextColumn("Nama pemasok"),
            "jenis_usaha": None,
            "kode_bahan": st.column_config.TextColumn("Bahan"),
            "nama_bahan": st.column_config.TextColumn("Nama bahan"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "grade_standar": st.column_config.TextColumn("Grade"),
            "suhu_maks_C": st.column_config.NumberColumn("Suhu maks (°C)", format="%.0f"),
            "standar_kualitas_disepakati": st.column_config.TextColumn(
                "Standar kualitas", width="large"
            ),
            "toleransi_reject": st.column_config.NumberColumn(
                "Toleransi reject", format="percent"
            ),
            "harga_acuan_per_satuan": st.column_config.NumberColumn(
                "Harga acuan (Rp)", format="%.0f"
            ),
        },
    )
    st.caption("Harga acuan dipakai sebagai pembanding saat penerimaan bahan.")

with tab_kebutuhan:
    st.dataframe(
        calc.kebutuhan_bahan(),
        hide_index=True,
        column_config={
            "id_kebutuhan": st.column_config.TextColumn("ID", pinned=True),
            "kode_produk": st.column_config.TextColumn("Produk"),
            "nama_produk": st.column_config.TextColumn("Nama produk"),
            "kode_bahan": st.column_config.TextColumn("Bahan"),
            "nama_bahan": st.column_config.TextColumn("Nama bahan"),
            "qty_per_100_pack": st.column_config.NumberColumn("Per 100 pack", format="%.2f"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "waste_standar": st.column_config.NumberColumn("Waste standar", format="percent"),
            "bahan_pengganti": st.column_config.TextColumn("Pengganti"),
            "catatan": st.column_config.TextColumn("Catatan", width="medium"),
        },
    )
    st.caption(
        "Rencana kebutuhan batch = qty_per_100_pack × target_pack ÷ 100. "
        "Angka ini simulasi, bukan resep sebenarnya."
    )

with tab_util:
    st.subheader("Sumber data")
    sumber = db._sumber_excel()
    st.write(
        f"Data awal diimpor dari: `{sumber}`" if sumber else "File Excel sumber tidak ditemukan."
    )
    st.caption(
        "Database SQLite: `data/pengadaan.db`. Semua input dari aplikasi tersimpan di sana "
        "sehingga dashboard langsung ikut berubah."
    )

    st.subheader("Kembalikan ke data awal")
    st.caption("Semua penerimaan, batch, dan hasil yang Anda tambahkan akan dihapus.")
    konfirmasi = st.checkbox("Saya yakin ingin mengembalikan data simulasi ke kondisi awal")
    if st.button("Reset data", icon=":material/restart_alt:", disabled=not konfirmasi):
        actions.reset_data()
        ui.set_flash("Data dikembalikan ke kondisi awal dari file Excel.")
        st.rerun()

    st.subheader("Pasang data sumber")
    berkas = st.file_uploader("Unggah file Excel dummy (.xlsx)", type=["xlsx"])
    if berkas is not None:
        tujuan = db.DATA_DIR / "sumber_data.xlsx"
        tujuan.write_bytes(berkas.getbuffer())
        st.success(f"File disimpan ke {tujuan}. Klik Reset data untuk memuat isinya.")
