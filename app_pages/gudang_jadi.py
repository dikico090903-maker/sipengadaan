import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from core import calc, ui

st.title("Gudang jadi")
st.caption("Produk jadi yang masuk dari produksi, reject, dan pemantauan kedaluwarsa.")

stok = calc.stok_produk_jadi()
hasil = calc.hasil_produksi()

acuan = hasil["tanggal"].max() if not hasil.empty else pd.Timestamp.today()
hasil = hasil.assign(
    sisa_hari=(hasil["tgl_kedaluwarsa"] - acuan).dt.days if not hasil.empty else [],
)

ui.kartu_kpi(
    [
        {
            "label": row.nama_produk,
            "value": f"{ui.angka(row.stok_gudang_jadi)} pack",
            "help": f"{row.jumlah_batch_selesai} batch selesai · "
                    f"reject {ui.angka(row.total_reject)} pack",
        }
        for row in stok.itertuples()
    ]
    + [
        {
            "label": "Reject keseluruhan",
            "value": ui.persen(
                stok["total_reject"].sum() / stok["total_diproduksi"].sum()
                if stok["total_diproduksi"].sum()
                else 0
            ),
            "help": "Total pack reject dibagi total pack diproduksi.",
        },
        {
            "label": "Mendekati kedaluwarsa",
            "value": f"{int((hasil['sisa_hari'] <= 30).sum()) if not hasil.empty else 0}",
            "help": "Batch dengan sisa umur simpan 30 hari atau kurang.",
        },
    ]
)

tab_stok, tab_hasil, tab_fefo = st.tabs(
    ["Stok produk jadi", "Hasil produksi", "Kedaluwarsa (FEFO)"]
)

# ---------------------------------------------------------------------------
# Stok
# ---------------------------------------------------------------------------
with tab_stok:
    kiri, kanan = st.columns([1, 1], gap="large")

    with kiri, st.container(border=True):
        st.subheader("Posisi stok")
        st.dataframe(
            stok,
            hide_index=True,
            column_config={
                "kode_produk": st.column_config.TextColumn("Kode", pinned=True),
                "nama_produk": st.column_config.TextColumn("Produk"),
                "masa_simpan_hari": st.column_config.NumberColumn("Umur simpan (hari)"),
                "lokasi_simpan": st.column_config.TextColumn("Lokasi"),
                "jumlah_batch_selesai": st.column_config.NumberColumn("Batch"),
                "total_diproduksi": st.column_config.NumberColumn("Diproduksi", format="%.0f"),
                "total_reject": st.column_config.NumberColumn("Reject", format="%.0f"),
                "stok_gudang_jadi": st.column_config.NumberColumn("Stok (pack)", format="%.0f"),
                "reject_persen": st.column_config.NumberColumn("Reject %", format="percent"),
            },
        )
        st.caption("Stok gudang jadi hanya mencatat barang masuk; penjualan di luar lingkup.")

    with kanan, st.container(border=True):
        st.subheader("Produksi vs stok per produk")
        grafik_data = stok.melt(
            id_vars="nama_produk",
            value_vars=["total_diproduksi", "total_reject", "stok_gudang_jadi"],
            var_name="Jenis",
            value_name="Pack",
        ).replace(
            {
                "total_diproduksi": "Diproduksi",
                "total_reject": "Reject",
                "stok_gudang_jadi": "Stok gudang jadi",
            }
        )
        grafik = (
            alt.Chart(grafik_data)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("nama_produk:N", title=None, axis=alt.Axis(labelAngle=0)),
                xOffset="Jenis:N",
                y=alt.Y("Pack:Q", title="Pack"),
                color=alt.Color(
                    "Jenis:N",
                    title=None,
                    legend=alt.Legend(orient="bottom"),
                    scale=alt.Scale(range=["#166534", "#B45309", "#0E7490"]),
                ),
                tooltip=["nama_produk:N", "Jenis:N", alt.Tooltip("Pack:Q", format=",.0f")],
            )
            .properties(height=300)
        )
        st.altair_chart(grafik)

# ---------------------------------------------------------------------------
# Hasil produksi
# ---------------------------------------------------------------------------
with tab_hasil:
    f1, f2 = st.columns([2, 1], vertical_alignment="bottom")
    with f1:
        pilih_produk = st.multiselect(
            "Produk",
            stok["kode_produk"].tolist(),
            format_func=dict(zip(stok["kode_produk"], stok["nama_produk"])).get,
            placeholder="Semua produk",
        )
    with f2:
        hanya_selisih = st.toggle("Hanya yang ada selisih", value=False)

    data = hasil.copy()
    if pilih_produk:
        data = data[data["kode_produk"].isin(pilih_produk)]
    if hanya_selisih:
        data = data[data["selisih_serah_terima"].abs() >= 1]

    st.dataframe(
        data.sort_values("tanggal", ascending=False),
        hide_index=True,
        height=420,
        column_config={
            "id_hasil": st.column_config.TextColumn("ID", pinned=True),
            "no_surat_jalan": st.column_config.TextColumn("Surat jalan"),
            "id_batch": st.column_config.TextColumn("Batch"),
            "tanggal": st.column_config.DateColumn("Tanggal", format="DD/MM/YYYY"),
            "kode_produk": st.column_config.TextColumn("Kode"),
            "nama_produk": st.column_config.TextColumn("Produk"),
            "masa_simpan_hari": None,
            "lokasi_simpan": None,
            "qty_diproduksi": st.column_config.NumberColumn("Diproduksi", format="%.0f"),
            "qty_reject": st.column_config.NumberColumn("Reject", format="%.0f"),
            "qty_diserahkan": st.column_config.NumberColumn("Diserahkan", format="%.0f"),
            "qty_diterima_gudang_jadi": st.column_config.NumberColumn("Diterima", format="%.0f"),
            "selisih_serah_terima": st.column_config.NumberColumn("Selisih", format="%.0f"),
            "tgl_kedaluwarsa": st.column_config.DateColumn(
                "Kedaluwarsa", format="DD/MM/YYYY"
            ),
            "sisa_hari": st.column_config.NumberColumn("Sisa hari"),
            "petugas_gudang_jadi": st.column_config.TextColumn("Petugas"),
            "status_terima": st.column_config.TextColumn("Status terima"),
            "reject_persen": st.column_config.NumberColumn("Reject %", format="percent"),
        },
    )
    st.caption(
        "Selisih = (diproduksi − reject) − diterima gudang jadi. Nilai selisih yang tidak nol "
        "menandakan surat jalan “Diterima, ada selisih”."
    )

# ---------------------------------------------------------------------------
# FEFO
# ---------------------------------------------------------------------------
with tab_fefo:
    if hasil.empty:
        st.caption("Belum ada hasil produksi.")
    else:
        menjelang = hasil.sort_values("tgl_kedaluwarsa")
        batas = menjelang[menjelang["sisa_hari"] <= 30]
        b1, b2 = st.columns(2)
        b1.metric("Batch mendekati kedaluwarsa (≤30 hari)", f"{len(batas)}", border=True)
        b2.metric(
            "Sudah melewati tanggal kedaluwarsa",
            f"{int((menjelang['sisa_hari'] < 0).sum())}",
            border=True,
        )
        st.dataframe(
            menjelang[
                ["id_batch", "nama_produk", "tanggal", "tgl_kedaluwarsa", "sisa_hari",
                 "qty_diterima_gudang_jadi", "lokasi_simpan"]
            ].head(30),
            hide_index=True,
            column_config={
                "id_batch": st.column_config.TextColumn("Batch", pinned=True),
                "nama_produk": st.column_config.TextColumn("Produk"),
                "tanggal": st.column_config.DateColumn("Produksi", format="DD/MM/YYYY"),
                "tgl_kedaluwarsa": st.column_config.DateColumn(
                    "Kedaluwarsa", format="DD/MM/YYYY"
                ),
                "sisa_hari": st.column_config.NumberColumn("Sisa hari"),
                "qty_diterima_gudang_jadi": st.column_config.NumberColumn("Pack", format="%.0f"),
                "lokasi_simpan": st.column_config.TextColumn("Lokasi"),
            },
        )
        st.caption(
            f"Sisa hari dihitung dari tanggal data terakhir ({acuan.strftime('%d/%m/%Y')}). "
            "Produk disimpan maksimal 90 hari di freezer produk jadi."
        )
