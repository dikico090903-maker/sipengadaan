import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from core import calc, export, ui

st.title("Dashboard pengadaan & produksi")
st.caption("Periode 1 Juni – 30 November 2026 · data simulasi PBL Sistem Informasi Agribisnis")

terima = calc.penerimaan()
batch = calc.batch_produksi()
hasil = calc.hasil_produksi()
stok = calc.stok_bahan()
waste = calc.waste_batch()
produk = calc.master_produk()
daftar_produk = produk.set_index("kode_produk")["nama_produk"].to_dict()

# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------

with st.sidebar:
    st.subheader("Filter")
    awal = min(terima["tanggal"].min(), batch["tanggal_mulai"].min()).date()
    akhir = max(terima["tanggal"].max(), batch["tanggal_mulai"].max()).date()
    rentang = st.date_input("Periode", value=(awal, akhir), min_value=awal, max_value=akhir)
    pilih_produk = st.multiselect(
        "Produk",
        options=list(daftar_produk),
        format_func=daftar_produk.get,
        default=list(daftar_produk),
        help="Mempengaruhi kartu produksi dan grafik pack.",
    )

if isinstance(rentang, tuple) and len(rentang) == 2:
    mulai, selesai = rentang
else:
    mulai, selesai = awal, akhir

mask = lambda df, kolom: (df[kolom].dt.date >= mulai) & (df[kolom].dt.date <= selesai)

terima_f = terima[mask(terima, "tanggal")]
batch_f = batch[mask(batch, "tanggal_mulai") & batch["kode_produk"].isin(pilih_produk)]
hasil_f = hasil[mask(hasil, "tanggal") & hasil["kode_produk"].isin(pilih_produk)]

# ---------------------------------------------------------------------------
# KPI
# ---------------------------------------------------------------------------

bulanan_nilai = (
    terima_f.assign(bulan=terima_f["tanggal"].dt.to_period("M").dt.to_timestamp())
    .groupby("bulan")["total_nilai_Rp"]
    .sum()
    .tolist()
)
bulanan_pack = (
    hasil_f.assign(bulan=hasil_f["tanggal"].dt.to_period("M").dt.to_timestamp())
    .groupby("bulan")["qty_diterima_gudang_jadi"]
    .sum()
    .tolist()
)

nilai = terima_f["total_nilai_Rp"].sum()
ada_tolak = int((terima_f["qty_ditolak"] > 0).sum())
ikan_kg = terima_f.loc[terima_f["kode_bahan"] == "BB-01", "qty_diterima"].sum()
bawah_min = stok[stok["status_stok"] == "Di bawah minimum"]

waste_f = waste[mask(waste, "tanggal_mulai") & waste["kode_produk"].isin(pilih_produk)]
waste_f = waste_f[~waste_f["belum_diisi"]]
keluar_ikan = waste_f.loc[waste_f["kode_bahan"] == "BB-01", "qty_keluar_gudang"].sum()
waste_rate = (
    waste_f.loc[waste_f["kode_bahan"] == "BB-01", "qty_waste"].sum() / keluar_ikan
    if keluar_ikan
    else 0.0
)

with st.container(horizontal=True, gap="small"):
    st.metric(
        "Nilai pengadaan",
        ui.rupiah_singkat(nilai),
        help=ui.rupiah(nilai),
        border=True,
        chart_data=bulanan_nilai,
        chart_type="bar",
    )
    st.metric(
        "Penerimaan bahan",
        f"{len(terima_f)}",
        delta=f"{ada_tolak} ada bahan ditolak",
        delta_color="inverse",
        border=True,
    )
    st.metric(
        "Ikan tenggiri diterima",
        ui.kg(ikan_kg),
        border=True,
        chart_data=bulanan_nilai,
        chart_type="line",
    )
    st.metric(
        "Pack masuk gudang jadi",
        ui.angka(hasil_f["qty_diterima_gudang_jadi"].sum()),
        border=True,
        chart_data=bulanan_pack,
        chart_type="bar",
    )
    st.metric(
        "Batch selesai",
        f"{int((batch_f['status'] == 'Selesai').sum())}/{len(batch_f)}",
        border=True,
    )
    st.metric(
        "Waste ikan",
        ui.persen(waste_rate),
        delta="standar 60%",
        delta_color="off",
        border=True,
        help="Rata-rata tertimbang waste ikan terhadap bahan keluar.",
    )
    st.metric(
        "Bahan di bawah minimum",
        f"{len(bawah_min)}",
        delta=", ".join(bawah_min["nama_bahan"]) if len(bawah_min) else "semua aman",
        delta_color="inverse",
        border=True,
    )

# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------

kiri, kanan = st.columns(2)

with kiri, st.container(border=True):
    st.subheader("Nilai pengadaan per bulan")
    rekap = (
        terima_f.assign(bulan=terima_f["tanggal"].dt.to_period("M").dt.to_timestamp())
        .groupby("bulan")
        .agg(nilai=("total_nilai_Rp", "sum"), transaksi=("id_penerimaan", "count"))
        .reset_index()
    )
    grafik = (
        alt.Chart(rekap)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#15803D")
        .encode(
            x=alt.X("bulan:T", title=None, axis=alt.Axis(format="%b %Y", labelAngle=0)),
            y=alt.Y("nilai:Q", title="Nilai (Rp)", axis=alt.Axis(format="~s")),
            tooltip=[
                alt.Tooltip("bulan:T", title="Bulan", format="%B %Y"),
                alt.Tooltip("nilai:Q", title="Nilai", format=",.0f"),
                alt.Tooltip("transaksi:Q", title="Transaksi"),
            ],
        )
        .properties(height=260)
    )
    st.altair_chart(grafik)

with kanan, st.container(border=True):
    st.subheader("Pack masuk gudang jadi per bulan")
    pack = (
        hasil_f.assign(bulan=hasil_f["tanggal"].dt.to_period("M").dt.to_timestamp())
        .pivot_table(
            index="bulan", columns="nama_produk", values="qty_diterima_gudang_jadi",
            aggfunc="sum", fill_value=0,
        )
        .reset_index()
        .melt(id_vars="bulan", var_name="Produk", value_name="Pack")
    )
    grafik = (
        alt.Chart(pack)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("bulan:T", title=None, axis=alt.Axis(format="%b %Y", labelAngle=0)),
            y=alt.Y("Pack:Q", title="Pack", stack="zero"),
            color=alt.Color(
                "Produk:N",
                title=None,
                legend=alt.Legend(orient="bottom"),
                scale=alt.Scale(range=["#166534", "#4D7C0F", "#A3B18A"]),
            ),
            tooltip=[
                alt.Tooltip("bulan:T", title="Bulan", format="%B %Y"),
                alt.Tooltip("Produk:N"),
                alt.Tooltip("Pack:Q", format=",.0f"),
            ],
        )
        .properties(height=260)
    )
    st.altair_chart(grafik)

# ---------------------------------------------------------------------------
# Perlu perhatian
# ---------------------------------------------------------------------------

st.subheader("Perlu perhatian")
k1, k2, k3 = st.columns(3)

with k1, st.container(border=True):
    st.markdown("**Stok di bawah minimum**")
    if bawah_min.empty:
        st.caption("Semua bahan di atas stok minimum.")
    else:
        for row in bawah_min.itertuples():
            st.markdown(
                f"{row.nama_bahan} — **{ui.angka(row.stok_akhir, 2)} {row.satuan}** "
                f":gray[(min. {ui.angka(row.stok_minimum)})]"
            )
        st.caption("Segera lakukan pengadaan ulang.")

with k2, st.container(border=True):
    lewat = waste[waste["status_waste"] == "Melebihi standar"]
    st.markdown("**Waste melebihi standar**")
    if lewat.empty:
        st.caption("Tidak ada item waste melebihi standar.")
    else:
        ringkas = (
            lewat.groupby(["id_batch", "nama_bahan"])
            .agg(waste=("waste_persen", "max"), standar=("waste_standar", "first"))
            .reset_index()
            .sort_values("waste", ascending=False)
            .head(5)
        )
        for row in ringkas.itertuples():
            st.markdown(
                f"{row.id_batch} · {row.nama_bahan} — **{ui.persen(row.waste)}** "
                f":gray[(standar {ui.persen(row.standar)})]"
            )
        st.caption(f"{len(lewat)} item melebihi standar (toleransi +2 poin %).")

with k3, st.container(border=True):
    selisih = hasil[hasil["selisih_serah_terima"].abs() >= 1]
    st.markdown("**Selisih serah terima gudang jadi**")
    if selisih.empty:
        st.caption("Tidak ada selisih serah terima.")
    else:
        for row in selisih.head(5).itertuples():
            st.markdown(
                f"{row.no_surat_jalan} · {row.nama_produk} — "
                f"**{ui.angka(row.selisih_serah_terima)} pack**"
            )
        st.caption(f"{len(selisih)} surat jalan dengan selisih.")

# ---------------------------------------------------------------------------
# Kinerja pemasok
# ---------------------------------------------------------------------------

with st.container(border=True):
    st.subheader("Kinerja pemasok")
    if terima_f.empty:
        st.caption("Tidak ada penerimaan pada periode ini.")
    else:
        pemasok = (
            terima_f.groupby(["id_pemasok", "nama_pemasok", "jenis_usaha"])
            .agg(
                transaksi=("id_penerimaan", "count"),
                volume_diterima=("qty_diterima", "sum"),
                nilai=("total_nilai_Rp", "sum"),
                ditolak=("qty_ditolak", "sum"),
                dikirim=("qty_dikirim", "sum"),
            )
            .reset_index()
        )
        pemasok["reject"] = pemasok["ditolak"] / pemasok["dikirim"].where(pemasok["dikirim"] > 0)
        pemasok = pemasok.sort_values("nilai", ascending=False)
        st.dataframe(
            pemasok,
            hide_index=True,
            column_config={
                "id_pemasok": st.column_config.TextColumn("Kode"),
                "nama_pemasok": st.column_config.TextColumn("Pemasok", pinned=True),
                "jenis_usaha": st.column_config.TextColumn("Jenis usaha"),
                "transaksi": st.column_config.NumberColumn("Transaksi"),
                "volume_diterima": st.column_config.NumberColumn("Volume diterima", format="%.2f"),
                "nilai": st.column_config.NumberColumn("Nilai (Rp)", format="%.0f"),
                "ditolak": st.column_config.NumberColumn("Ditolak", format="%.2f"),
                "dikirim": None,
                "reject": st.column_config.NumberColumn("Reject", format="percent"),
            },
        )
        st.caption(
            "Reject = bahan ditolak saat inspeksi dibagi total kiriman. "
            "Ikan dipasok dua pemasok, sehingga keduanya bisa dibandingkan langsung."
        )

# ---------------------------------------------------------------------------
# Unduh laporan
# ---------------------------------------------------------------------------

with st.container(border=True):
    st.subheader("Laporan periode ini")
    kiri, kanan = st.columns([1, 2], vertical_alignment="center")
    with kiri:
        if st.button("Siapkan file Excel", icon=":material/table_view:", type="primary"):
            with st.spinner("Menyusun laporan…"):
                isi = export.buat_excel(mulai, selesai)
            st.session_state["laporan_dashboard"] = {
                "isi": isi,
                "nama": export.nama_berkas(mulai, selesai),
                "periode": f"{mulai:%d/%m/%Y} – {selesai:%d/%m/%Y}",
            }
    with kanan:
        tersimpan = st.session_state.get("laporan_dashboard")
        if tersimpan:
            st.download_button(
                f"Unduh {tersimpan['nama']}",
                data=tersimpan["isi"],
                file_name=tersimpan["nama"],
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:",
            )
            st.caption(f"Periode {tersimpan['periode']} · seluruh sheet laporan.")
        else:
            st.caption("Klik tombol untuk membuat file Excel berisi seluruh tabel laporan.")
