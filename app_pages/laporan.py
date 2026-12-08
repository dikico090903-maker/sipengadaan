import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from core import calc, export, ui

st.title("Laporan & ekspor")
st.caption(
    "Susun laporan periode tertentu lalu unduh sebagai file Excel berformat "
    "(siap dilampirkan pada laporan PBL atau dicetak)."
)

terima = calc.penerimaan()
batch = calc.batch_produksi()

awal = min(terima["tanggal"].min(), batch["tanggal_mulai"].min()).date()
akhir = max(terima["tanggal"].max(), batch["tanggal_mulai"].max()).date()

with st.container(border=True):
    kiri, kanan = st.columns([1, 2], vertical_alignment="bottom")
    with kiri:
        rentang = st.date_input(
            "Periode laporan", value=(awal, akhir), min_value=awal, max_value=akhir
        )
    mulai, selesai = (
        rentang if isinstance(rentang, tuple) and len(rentang) == 2 else (awal, akhir)
    )

    semua_bagian = list(export.kumpulkan_data(mulai, selesai, None).keys())
    with kanan:
        bagian = st.multiselect(
            "Bagian yang disertakan",
            semua_bagian,
            default=semua_bagian,
            help="Kosongkan bila hanya ingin membuat sheet Ringkasan.",
        )

data = export.kumpulkan_data(mulai, selesai, bagian)
peta = dict(export.indikator(mulai, selesai))

ui.kartu_kpi(
    [
        {"label": "Penerimaan", "value": ui.angka(peta["Jumlah penerimaan bahan baku"])},
        {"label": "Nilai pengadaan", "value": ui.rupiah_singkat(peta["Nilai pengadaan bahan baku (Rp)"])},
        {"label": "Batch produksi", "value": f"{peta['Jumlah batch produksi']}"},
        {"label": "Pack diproduksi", "value": ui.angka(peta["Total pack diproduksi"])},
        {
            "label": "Reject",
            "value": ui.persen(peta["Persentase reject"]),
            "help": f"{ui.angka(peta['Total pack reject'])} pack reject",
        },
        {"label": "Waste ikan", "value": ui.persen(peta["Waste ikan rata-rata"])},
    ]
)

st.subheader("Isi file Excel")
if data:
    st.dataframe(
        pd.DataFrame(
            [
                {"Sheet": nama, "Baris": len(df), "Kolom": len(df.columns)}
                for nama, df in data.items()
            ]
        ),
        hide_index=True,
        column_config={
            "Sheet": st.column_config.TextColumn("Sheet", pinned=True),
            "Baris": st.column_config.NumberColumn("Baris", format="%d"),
            "Kolom": st.column_config.NumberColumn("Kolom", format="%d"),
        },
    )
else:
    st.caption("Belum ada tabel dipilih — file hanya berisi sheet Ringkasan.")

with st.container(border=True):
    st.subheader("Unduh laporan")
    k1, k2 = st.columns([1, 2], vertical_alignment="center")
    with k1:
        siapkan = st.button("Siapkan file Excel", type="primary", icon=":material/table_view:")
    with k2:
        st.caption(
            "File berisi sheet Ringkasan (indikator pokok), tabel transaksi terpilih, "
            "rekap bulanan, stok, dan master data — lengkap dengan header berwarna, "
            "filter, dan format angka Rupiah/persentase."
        )

if siapkan:
    with st.spinner("Menyusun laporan Excel…"):
        isi = export.buat_excel(mulai, selesai, bagian)
    st.session_state["laporan_excel"] = {
        "isi": isi,
        "nama": export.nama_berkas(mulai, selesai),
        "periode": f"{mulai:%d/%m/%Y} – {selesai:%d/%m/%Y}",
        "ukuran": len(isi) / 1024,
    }

tersimpan = st.session_state.get("laporan_excel")
if tersimpan:
    st.success(
        f"File siap: **{tersimpan['nama']}** · periode {tersimpan['periode']} · "
        f"{ui.angka(tersimpan['ukuran'], 0)} KB"
    )
    st.download_button(
        "Unduh file Excel",
        data=tersimpan["isi"],
        file_name=tersimpan["nama"],
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        icon=":material/download:",
    )

st.subheader("Ekspor cepat satu tabel (CSV)")
if data:
    pilih_sheet = st.selectbox("Tabel", list(data.keys()))
    tabel = data[pilih_sheet]
    st.dataframe(tabel.head(20), hide_index=True)
    st.download_button(
        f"Unduh {pilih_sheet} (CSV)",
        data=tabel.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{pilih_sheet.lower().replace(' ', '_').replace('&', 'dan')}.csv",
        mime="text/csv",
        icon=":material/download:",
    )
    st.caption(
        "CSV memakai pemisah koma dan encoding UTF-8 dengan BOM, sehingga langsung "
        "terbaca rapi saat dibuka di Excel."
    )
else:
    st.caption("Pilih minimal satu bagian untuk mengekspor tabel sebagai CSV.")
