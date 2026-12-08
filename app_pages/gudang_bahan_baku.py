import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from core import actions, calc, ui

st.title("Gudang bahan baku")
st.caption("Terima bahan, periksa mutu, dan keluarkan bahan ke produksi.")
ui.tampilkan_flash()

terima = calc.penerimaan()
stok = calc.stok_bahan()
lot = calc.lot_bahan()
bahan = calc.master_bahan()
pemasok = calc.master_pemasok()
standar = calc.pemasok_bahan_standar()
surat_jalan = calc.db.query(
    "SELECT * FROM surat_jalan WHERE jenis = 'Gudang bahan baku ke Produksi' "
    "ORDER BY tanggal DESC, no_surat_jalan DESC"
)

label_bahan = {
    r.kode_bahan: f"{r.kode_bahan} · {r.nama_bahan} ({r.satuan})"
    for r in bahan.itertuples()
}

tab_terima, tab_catat, tab_stok, tab_keluar = st.tabs(
    ["Penerimaan", "Catat penerimaan", "Stok & lot", "Keluar ke produksi"]
)

# ---------------------------------------------------------------------------
# Tab 1 — daftar penerimaan
# ---------------------------------------------------------------------------
with tab_terima:
    f1, f2, f3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    with f1:
        pilih_bahan = st.multiselect(
            "Bahan", list(label_bahan), format_func=label_bahan.get, placeholder="Semua bahan"
        )
    with f2:
        pilih_pemasok = st.multiselect(
            "Pemasok", pemasok["id_pemasok"].tolist(),
            format_func=dict(zip(pemasok["id_pemasok"], pemasok["nama_pemasok"])).get,
            placeholder="Semua pemasok",
        )
    with f3:
        hanya_tolak = st.toggle("Ada tolak", value=False)

    data = terima.copy()
    if pilih_bahan:
        data = data[data["kode_bahan"].isin(pilih_bahan)]
    if pilih_pemasok:
        data = data[data["id_pemasok"].isin(pilih_pemasok)]
    if hanya_tolak:
        data = data[data["qty_ditolak"] > 0]

    ui.kartu_kpi(
        [
            {"label": "Transaksi", "value": f"{len(data)}"},
            {"label": "Nilai", "value": ui.rupiah_singkat(data["total_nilai_Rp"].sum())},
            {"label": "Volume diterima", "value": ui.angka(data["qty_diterima"].sum(), 1)},
            {
                "label": "Reject",
                "value": ui.persen(
                    data["qty_ditolak"].sum() / data["qty_dikirim"].sum()
                    if data["qty_dikirim"].sum()
                    else 0
                ),
            },
        ]
    )

    st.dataframe(
        data.sort_values(["tanggal", "id_penerimaan"], ascending=False),
        hide_index=True,
        height=420,
        column_config={
            "id_penerimaan": st.column_config.TextColumn("ID", pinned=True),
            "tanggal": st.column_config.DateColumn("Tanggal", format="DD/MM/YYYY"),
            "no_surat_jalan_pemasok": st.column_config.TextColumn("SJ pemasok"),
            "id_pemasok": st.column_config.TextColumn("Pemasok"),
            "nama_pemasok": st.column_config.TextColumn("Nama pemasok"),
            "jenis_usaha": None,
            "kode_bahan": st.column_config.TextColumn("Bahan"),
            "nama_bahan": st.column_config.TextColumn("Nama bahan"),
            "kategori": None,
            "satuan": st.column_config.TextColumn("Satuan"),
            "grade": st.column_config.TextColumn("Grade"),
            "qty_dikirim": st.column_config.NumberColumn("Dikirim", format="%.2f"),
            "qty_ditolak": st.column_config.NumberColumn("Ditolak", format="%.2f"),
            "qty_diterima": st.column_config.NumberColumn("Diterima", format="%.2f"),
            "suhu_C": st.column_config.NumberColumn("Suhu (°C)", format="%.1f"),
            "hasil_inspeksi": st.column_config.TextColumn("Inspeksi"),
            "alasan_tolak": st.column_config.TextColumn("Alasan tolak"),
            "harga_satuan": st.column_config.NumberColumn("Harga/satuan", format="%.0f"),
            "total_nilai_Rp": st.column_config.NumberColumn("Nilai (Rp)", format="%.0f"),
            "petugas_gudang_bahan": st.column_config.TextColumn("Petugas"),
            "harga_acuan_per_satuan": None,
            "suhu_maks_C": None,
            "grade_standar": None,
            "reject_persen": st.column_config.NumberColumn("Reject", format="percent"),
            "suhu_melebihi": None,
            "harga_deviasi": None,
            "harga_menyimpang": None,
            "catatan_sistem": st.column_config.TextColumn("Catatan sistem", width="medium"),
        },
    )
    st.caption(
        "Kolom *Catatan sistem* menandai suhu di atas batas, harga menyimpang >10% "
        "dari acuan, dan bahan ditolak."
    )

# ---------------------------------------------------------------------------
# Tab 2 — form penerimaan
# ---------------------------------------------------------------------------
with tab_catat:
    kiri, kanan = st.columns([1, 1], gap="large")

    with kiri:
        st.subheader("Data penerimaan")
        kode_bahan = st.selectbox(
            "Bahan", list(label_bahan), format_func=label_bahan.get, index=0
        )
        opsi_pemasok = standar[standar["kode_bahan"] == kode_bahan]
        if opsi_pemasok.empty:
            opsi_pemasok = pemasok.assign(harga_acuan_per_satuan=0, suhu_maks_C=None)
        id_pemasok = st.selectbox(
            "Pemasok",
            opsi_pemasok["id_pemasok"].tolist(),
            format_func=dict(zip(pemasok["id_pemasok"], pemasok["nama_pemasok"])).get,
        )
        tanggal = st.date_input(
            "Tanggal terima",
            value=(terima["tanggal"].max() + pd.Timedelta(days=1)).date(),
        )
        grade = st.text_input("Grade", value="A" if kode_bahan == "BB-01" else "Standar")

    suhu_maks = None
    harga_acuan = 0.0
    detail_standar = standar[
        (standar["kode_bahan"] == kode_bahan) & (standar["id_pemasok"] == id_pemasok)
    ]
    if not detail_standar.empty:
        baris = detail_standar.iloc[0]
        suhu_maks = baris["suhu_maks_C"]
        harga_acuan = float(baris["harga_acuan_per_satuan"])

    with kanan:
        st.subheader("Inspeksi mutu")
        qty_dikirim = st.number_input("Jumlah dikirim", min_value=0.0, value=100.0, step=1.0)
        qty_ditolak = st.number_input("Jumlah ditolak", min_value=0.0, value=0.0, step=1.0)
        alasan = st.selectbox(
            "Alasan tolak",
            [
                "-",
                "Sebagian ikan suhu di atas 4 C dan mata keruh",
                "Telur pecah atau retak saat pengiriman",
                "Sak robek dan tepung lembap",
                "Sebagian gula aren berjamur atau terlalu lembek",
            ],
        )
        suhu = st.number_input(
            "Suhu saat terima (°C)",
            value=2.0,
            step=0.1,
            disabled=suhu_maks is None,
            help="Hanya dicatat untuk bahan yang punya batas suhu (ikan segar).",
        )
        harga = st.number_input(
            "Harga satuan (Rp)",
            min_value=0.0,
            value=harga_acuan,
            step=100.0,
            help="Otomatis terisi dari harga acuan pemasok.",
        )

    if not detail_standar.empty:
        with st.expander("Standar kualitas yang disepakati"):
            st.write(detail_standar.iloc[0]["standar_kualitas_disepakati"])
            st.caption(
                f"Grade standar: {detail_standar.iloc[0]['grade_standar']} · "
                f"toleransi reject {ui.persen(detail_standar.iloc[0]['toleransi_reject'])} · "
                f"harga acuan {ui.rupiah(harga_acuan)}"
            )

    diterima = max(qty_dikirim - qty_ditolak, 0)
    st.caption(
        f"Diterima **{ui.angka(diterima, 2)}** · nilai **{ui.rupiah(diterima * harga)}**"
    )

    peringatan = []
    if suhu_maks is not None and suhu > suhu_maks:
        peringatan.append(
            f"Suhu {suhu:.1f}°C melebihi batas {suhu_maks:.0f}°C — bahan sebaiknya ditolak."
        )
    if harga_acuan and abs(harga / harga_acuan - 1) > 0.10:
        peringatan.append(
            f"Harga menyimpang {ui.persen(harga / harga_acuan - 1)} dari acuan pemasok."
        )
    if qty_ditolak > 0 and alasan == "-":
        peringatan.append("Alasan penolakan wajib dipilih bila ada bahan ditolak.")
    for pesan in peringatan:
        st.warning(pesan)

    if st.button("Simpan penerimaan", type="primary", icon=":material/save:"):
        try:
            id_baru = actions.tambah_penerimaan(
                tanggal=tanggal,
                id_pemasok=id_pemasok,
                kode_bahan=kode_bahan,
                grade=grade,
                qty_dikirim=qty_dikirim,
                qty_ditolak=qty_ditolak,
                suhu_C=None if suhu_maks is None else float(suhu),
                alasan_tolak=alasan,
                harga_satuan=harga,
                petugas="Andi",
            )
        except ValueError as err:
            st.error(str(err))
        else:
            ui.set_flash(
                f"Penerimaan {id_baru} tersimpan · stok {label_bahan[kode_bahan]} diperbarui."
            )
            st.rerun()

# ---------------------------------------------------------------------------
# Tab 3 — stok & lot
# ---------------------------------------------------------------------------
with tab_stok:
    st.subheader("Posisi stok bahan baku")
    st.dataframe(
        stok,
        hide_index=True,
        column_config={
            "kode_bahan": st.column_config.TextColumn("Kode", pinned=True),
            "nama_bahan": st.column_config.TextColumn("Bahan"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "lokasi_simpan": st.column_config.TextColumn("Lokasi"),
            "total_masuk": st.column_config.NumberColumn("Masuk", format="%.2f"),
            "total_keluar": st.column_config.NumberColumn("Keluar", format="%.2f"),
            "sisa_kembali_dari_produksi": st.column_config.NumberColumn(
                "Sisa kembali", format="%.2f"
            ),
            "stok_akhir": st.column_config.NumberColumn("Stok akhir", format="%.2f"),
            "stok_minimum": st.column_config.NumberColumn("Minimum", format="%.0f"),
            "status_stok": st.column_config.TextColumn("Status"),
            "persen_dari_minimum": st.column_config.ProgressColumn(
                "Stok vs minimum", min_value=0, max_value=2, format="%.2f×"
            ),
        },
    )
    st.caption("Stok akhir = total masuk − total keluar + sisa yang dikembalikan produksi.")

    st.subheader("Lot penerimaan (FIFO)")
    pilih_lot = st.multiselect(
        "Filter bahan", list(label_bahan), format_func=label_bahan.get, placeholder="Semua bahan"
    )
    data_lot = lot[lot["sisa"] > 1e-6].copy()
    if pilih_lot:
        data_lot = data_lot[data_lot["kode_bahan"].isin(pilih_lot)]
    data_lot["umur_hari"] = (terima["tanggal"].max() - data_lot["tanggal"]).dt.days
    data_lot["status_pakai"] = "Siap pakai"
    data_lot.loc[
        (data_lot["kode_bahan"] == "BB-01") & (data_lot["umur_hari"] > 4), "status_pakai"
    ] = "Lewat batas simpan"
    st.dataframe(
        data_lot.sort_values(["kode_bahan", "tanggal"]),
        hide_index=True,
        column_config={
            "id_penerimaan": st.column_config.TextColumn("Lot", pinned=True),
            "tanggal": st.column_config.DateColumn("Terima", format="DD/MM/YYYY"),
            "kode_bahan": st.column_config.TextColumn("Bahan"),
            "nama_bahan": st.column_config.TextColumn("Nama"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "id_pemasok": st.column_config.TextColumn("Pemasok"),
            "nama_pemasok": st.column_config.TextColumn("Nama pemasok"),
            "qty_diterima": st.column_config.NumberColumn("Diterima", format="%.2f"),
            "qty_keluar": st.column_config.NumberColumn("Keluar", format="%.2f"),
            "sisa": st.column_config.NumberColumn("Sisa", format="%.2f"),
            "umur_hari": st.column_config.NumberColumn("Umur (hari)"),
            "status_pakai": st.column_config.TextColumn("Status"),
        },
    )
    st.caption(
        "Ikan segar dipakai maksimal 4 hari setelah diterima; lot yang lewat batas "
        "tidak dialokasikan ke batch baru."
    )

# ---------------------------------------------------------------------------
# Tab 4 — pengeluaran ke produksi
# ---------------------------------------------------------------------------
with tab_keluar:
    st.subheader("Surat jalan gudang bahan baku → produksi")
    if surat_jalan.empty:
        st.caption("Belum ada surat jalan.")
    else:
        pilih_sj = st.selectbox(
            "Pilih surat jalan", surat_jalan["no_surat_jalan"].tolist()
        )
        baris_sj = surat_jalan[surat_jalan["no_surat_jalan"] == pilih_sj].iloc[0]
        m1, m2, m3 = st.columns(3)
        m1.metric(
            "Tanggal", pd.Timestamp(baris_sj["tanggal"]).strftime("%d/%m/%Y"), border=True
        )
        m2.metric("Batch", baris_sj["id_batch"], border=True)
        m3.metric(
            "Pengirim → penerima",
            f"{baris_sj['pengirim']} → {baris_sj['penerima']}",
            border=True,
        )

        detail = calc.db.query(
            """
            SELECT p.id_detail, p.kode_bahan, b.nama_bahan, b.satuan,
                   p.id_penerimaan_lot, i.tanggal AS tanggal_lot, p.qty_keluar
            FROM pengeluaran_bahan p
            LEFT JOIN master_bahan b USING (kode_bahan)
            LEFT JOIN penerimaan_bahan i ON i.id_penerimaan = p.id_penerimaan_lot
            WHERE p.no_surat_jalan = ?
            ORDER BY p.id_detail
            """,
            (pilih_sj,),
        )
        st.dataframe(
            detail,
            hide_index=True,
            column_config={
                "id_detail": st.column_config.TextColumn("Detail"),
                "kode_bahan": st.column_config.TextColumn("Kode"),
                "nama_bahan": st.column_config.TextColumn("Bahan"),
                "satuan": st.column_config.TextColumn("Satuan"),
                "id_penerimaan_lot": st.column_config.TextColumn("Lot"),
                "tanggal_lot": st.column_config.DateColumn("Tanggal lot", format="DD/MM/YYYY"),
                "qty_keluar": st.column_config.NumberColumn("Keluar", format="%.2f"),
            },
        )
        st.caption("Satu bahan bisa diambil dari beberapa lot sekaligus (FIFO).")
