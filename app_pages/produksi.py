import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from core import actions, calc, ui

st.title("Produksi")
st.caption("Rencanakan batch, catat pemakaian bahan, waste, dan hasil produksi.")
ui.tampilkan_flash()

batch = calc.batch_produksi()
waste = calc.waste_batch()
produk = calc.master_produk()

label_produk = {
    r.kode_produk: f"{r.kode_produk} · {r.nama_produk}" for r in produk.itertuples()
}

selesai = batch[batch["status"] == "Selesai"]
ui.kartu_kpi(
    [
        {"label": "Total batch", "value": f"{len(batch)}"},
        {"label": "Batch selesai", "value": f"{len(selesai)}"},
        {"label": "Target pack", "value": ui.angka(batch["target_pack"].sum())},
        {"label": "Pack diterima gudang jadi", "value": ui.angka(selesai["pack_diterima"].sum())},
        {
            "label": "Reject",
            "value": ui.persen(
                selesai["qty_reject"].sum() / selesai["qty_diproduksi"].sum()
                if selesai["qty_diproduksi"].sum()
                else 0
            ),
        },
        {
            "label": "Waste melebihi standar",
            "value": f"{int((waste['status_waste'] == 'Melebihi standar').sum())}",
            "help": "Item bahan pada batch yang waste-nya di atas standar + 2 poin %.",
        },
    ]
)

tab_daftar, tab_buat, tab_waste, tab_selesai = st.tabs(
    ["Daftar batch", "Buat batch", "Input waste", "Selesaikan batch"]
)

# ---------------------------------------------------------------------------
# Tab 1 — daftar batch
# ---------------------------------------------------------------------------
with tab_daftar:
    f1, f2 = st.columns([1, 2], vertical_alignment="bottom")
    with f1:
        status = st.segmented_control("Status", ["Semua", "Selesai", "Proses"], default="Semua")
    with f2:
        pilih_produk = st.multiselect(
            "Produk", list(label_produk), format_func=label_produk.get, placeholder="Semua produk"
        )

    data = batch.copy()
    if status and status != "Semua":
        data = data[data["status"] == status]
    if pilih_produk:
        data = data[data["kode_produk"].isin(pilih_produk)]

    st.dataframe(
        data.sort_values("id_batch", ascending=False),
        hide_index=True,
        height=300,
        column_config={
            "id_batch": st.column_config.TextColumn("Batch", pinned=True),
            "tanggal_mulai": st.column_config.DateColumn("Mulai", format="DD/MM/YYYY"),
            "kode_produk": st.column_config.TextColumn("Kode"),
            "nama_produk": st.column_config.TextColumn("Produk"),
            "satuan": None,
            "masa_simpan_hari": None,
            "target_pack": st.column_config.NumberColumn("Target", format="%d"),
            "penanggung_jawab_produksi": st.column_config.TextColumn("PJ"),
            "status": st.column_config.TextColumn("Status"),
            "qty_diproduksi": st.column_config.NumberColumn("Diproduksi", format="%.0f"),
            "qty_reject": st.column_config.NumberColumn("Reject", format="%.0f"),
            "pack_diterima": st.column_config.NumberColumn("Masuk gudang", format="%.0f"),
            "capaian_persen": st.column_config.ProgressColumn(
                "Capaian", min_value=0, max_value=1.1, format="percent"
            ),
            "reject_persen": st.column_config.NumberColumn("Reject %", format="percent"),
        },
    )

    if not data.empty:
        pilih_batch = st.selectbox(
            "Lihat rincian bahan batch",
            data.sort_values("id_batch", ascending=False)["id_batch"],
        )
        rincian = waste[waste["id_batch"] == pilih_batch].copy()
        rincian = rincian.assign(
            rencana=rincian["rencana_qty"].round(2),
            keluar=rincian["qty_keluar_gudang"].round(2),
            waste=rincian["qty_waste"],
            sisa=rincian["qty_sisa_kembali"],
            terpakai=rincian["qty_terpakai"].round(2),
            standar=rincian["waste_standar"].map(ui.persen),
            waste_aktual=rincian["waste_persen"].map(ui.persen),
        )
        st.dataframe(
            rincian[
                ["id_kebutuhan", "nama_bahan", "satuan", "rencana", "keluar", "waste",
                 "sisa", "terpakai", "standar", "waste_aktual", "status_waste"]
            ],
            hide_index=True,
            column_config={
                "id_kebutuhan": st.column_config.TextColumn("Kebutuhan", pinned=True),
                "nama_bahan": st.column_config.TextColumn("Bahan"),
                "satuan": st.column_config.TextColumn("Satuan"),
                "rencana": st.column_config.NumberColumn("Rencana", format="%.2f"),
                "keluar": st.column_config.NumberColumn("Keluar", format="%.2f"),
                "waste": st.column_config.NumberColumn("Waste", format="%.2f"),
                "sisa": st.column_config.NumberColumn("Sisa kembali", format="%.2f"),
                "terpakai": st.column_config.NumberColumn("Terpakai", format="%.2f"),
                "standar": st.column_config.TextColumn("Standar"),
                "waste_aktual": st.column_config.TextColumn("Waste aktual"),
                "status_waste": st.column_config.TextColumn("Status"),
            },
        )

# ---------------------------------------------------------------------------
# Tab 2 — buat batch
# ---------------------------------------------------------------------------
with tab_buat:
    kiri, kanan = st.columns([1, 1], gap="large")
    with kiri:
        st.subheader("Rencana batch")
        tanggal = st.date_input(
            "Tanggal mulai",
            value=(batch["tanggal_mulai"].max() + pd.Timedelta(days=2)).date(),
        )
        kode_produk = st.selectbox("Produk", list(label_produk), format_func=label_produk.get)
        target = st.number_input("Target pack", min_value=10, max_value=1000, value=200, step=10)
        pj = st.selectbox("Penanggung jawab", ["Sari", "Budi", "Dewi"])
    with kanan:
        st.subheader("Serah terima bahan")
        pengirim = st.selectbox("Pengirim (gudang bahan baku)", ["Andi", "Rina"])
        penerima = st.selectbox("Penerima (produksi)", ["Sari", "Budi", "Dewi"], index=0)
        st.caption(
            "Saat batch dibuat, aplikasi otomatis menerbitkan surat jalan gudang → produksi "
            "dan mengambil bahan dari lot tertua (FIFO). Ikan hanya diambil dari lot "
            "maksimal 4 hari."
        )

    rencana = calc.kebutuhan_rencana(kode_produk, target)
    st.subheader("Kebutuhan bahan")
    tampil = rencana.assign(
        kebutuhan=rencana["rencana_qty"].round(2),
        tersedia=rencana["stok_tersedia"].round(2),
        status=rencana["cukup"].map({True: "Cukup", False: "Kurang"}),
    )
    st.dataframe(
        tampil[["id_kebutuhan", "nama_bahan", "satuan", "kebutuhan", "tersedia", "status"]],
        hide_index=True,
        column_config={
            "id_kebutuhan": st.column_config.TextColumn("Kebutuhan"),
            "nama_bahan": st.column_config.TextColumn("Bahan"),
            "satuan": st.column_config.TextColumn("Satuan"),
            "kebutuhan": st.column_config.NumberColumn("Kebutuhan", format="%.2f"),
            "tersedia": st.column_config.NumberColumn("Stok tersedia", format="%.2f"),
            "status": st.column_config.TextColumn("Status"),
        },
    )
    if (~rencana["cukup"]).any():
        st.error("Stok tidak mencukupi. Catat penerimaan bahan terlebih dahulu.")
    else:
        st.caption("Seluruh kebutuhan tersedia di gudang bahan baku.")

    if st.button(
        "Buat batch & terbitkan surat jalan",
        type="primary",
        icon=":material/add_box:",
        disabled=bool((~rencana["cukup"]).any()),
    ):
        try:
            hasil = actions.buat_batch(
                tanggal=tanggal,
                kode_produk=kode_produk,
                target_pack=target,
                penanggung_jawab=pj,
                pengirim=pengirim,
                penerima=penerima,
            )
        except ValueError as err:
            st.error(str(err))
        else:
            ui.set_flash(
                f"Batch {hasil['id_batch']} dibuat · surat jalan {hasil['no_surat_jalan']} · "
                f"{len(hasil['detail'])} baris pengeluaran bahan."
            )
            st.rerun()

# ---------------------------------------------------------------------------
# Tab 3 — input waste
# ---------------------------------------------------------------------------
with tab_waste:
    opsi = batch.sort_values("id_batch", ascending=False)
    label_batch = {
        r.id_batch: f"{r.id_batch} · {r.nama_produk} · {r.status}" for r in opsi.itertuples()
    }
    pilih = st.selectbox("Batch", opsi["id_batch"].tolist(), format_func=label_batch.get)
    rincian = waste[waste["id_batch"] == pilih]

    if rincian.empty:
        st.caption("Batch ini belum punya baris kebutuhan bahan.")
    else:
        with st.form(f"form_waste_{pilih}"):
            st.markdown("**Catat waste & sisa bahan yang dikembalikan**")
            for baris in rincian.itertuples():
                st.markdown(
                    f"**{baris.nama_bahan}** · keluar {ui.angka(baris.qty_keluar_gudang, 2)} "
                    f"{baris.satuan} · standar waste {ui.persen(baris.waste_standar)}"
                )
                c1, c2 = st.columns(2)
                c1.number_input(
                    "Waste",
                    min_value=0.0,
                    value=float(baris.qty_waste) if pd.notna(baris.qty_waste) else 0.0,
                    step=1.0 if baris.satuan == "butir" else 0.1,
                    key=f"waste_{pilih}_{baris.id_kebutuhan}",
                )
                c2.number_input(
                    "Sisa kembali",
                    min_value=0.0,
                    value=float(baris.qty_sisa_kembali)
                    if pd.notna(baris.qty_sisa_kembali)
                    else 0.0,
                    step=1.0 if baris.satuan == "butir" else 0.1,
                    key=f"sisa_{pilih}_{baris.id_kebutuhan}",
                )
            simpan = st.form_submit_button("Simpan waste", type="primary")

        if simpan:
            nilai = {
                baris.id_kebutuhan: (
                    st.session_state[f"waste_{pilih}_{baris.id_kebutuhan}"],
                    st.session_state[f"sisa_{pilih}_{baris.id_kebutuhan}"],
                )
                for baris in rincian.itertuples()
            }
            actions.simpan_waste(pilih, nilai)
            ui.set_flash(f"Waste batch {pilih} tersimpan.")
            st.rerun()

        st.dataframe(
            rincian.assign(
                standar=rincian["waste_standar"].map(ui.persen),
                aktual=rincian["waste_persen"].map(ui.persen),
            )[
                ["nama_bahan", "qty_keluar_gudang", "qty_waste", "qty_sisa_kembali",
                 "qty_terpakai", "standar", "aktual", "status_waste"]
            ],
            hide_index=True,
            column_config={
                "nama_bahan": st.column_config.TextColumn("Bahan"),
                "qty_keluar_gudang": st.column_config.NumberColumn("Keluar", format="%.2f"),
                "qty_waste": st.column_config.NumberColumn("Waste", format="%.2f"),
                "qty_sisa_kembali": st.column_config.NumberColumn("Sisa", format="%.2f"),
                "qty_terpakai": st.column_config.NumberColumn("Terpakai", format="%.2f"),
                "standar": st.column_config.TextColumn("Standar"),
                "aktual": st.column_config.TextColumn("Aktual"),
                "status_waste": st.column_config.TextColumn("Status"),
            },
        )

# ---------------------------------------------------------------------------
# Tab 4 — selesaikan batch
# ---------------------------------------------------------------------------
with tab_selesai:
    proses = batch[batch["status"] == "Proses"]
    if proses.empty:
        st.info("Tidak ada batch berstatus Proses. Buat batch baru terlebih dahulu.")
    else:
        label = {
            r.id_batch: f"{r.id_batch} · {r.nama_produk} · target {ui.angka(r.target_pack)} pack"
            for r in proses.itertuples()
        }
        pilih_selesai = st.selectbox(
            "Batch yang diselesaikan", proses["id_batch"].tolist(), format_func=label.get
        )
        baris = proses[proses["id_batch"] == pilih_selesai].iloc[0]

        with st.form("form_selesai"):
            c1, c2, c3 = st.columns(3)
            diproduksi = c1.number_input(
                "Qty diproduksi", min_value=0, value=int(baris["target_pack"]), step=1
            )
            reject = c2.number_input("Qty reject", min_value=0, value=0, step=1)
            diterima = c3.number_input(
                "Diterima gudang jadi",
                min_value=0,
                value=int(diproduksi - reject),
                step=1,
            )
            c4, c5 = st.columns(2)
            petugas = c4.selectbox("Petugas gudang jadi", ["Maya", "Hendra"])
            penerima_jadi = c5.selectbox("Penerima", ["Maya", "Hendra"], index=1)
            tanggal_selesai = st.date_input(
                "Tanggal serah terima",
                value=(baris["tanggal_mulai"] + pd.Timedelta(days=1)).date(),
            )
            kirim = st.form_submit_button("Selesaikan batch", type="primary")

        selisih = (diproduksi - reject) - diterima
        if selisih:
            st.warning(
                f"Ada selisih serah terima {ui.angka(selisih)} pack; surat jalan akan "
                "ditandai “Diterima, ada selisih”."
            )
        if diproduksi and reject / diproduksi > 0.05:
            st.warning("Reject di atas 5% dari jumlah diproduksi — periksa proses produksi.")

        if kirim:
            try:
                hasil = actions.selesaikan_batch(
                    id_batch=pilih_selesai,
                    tanggal=tanggal_selesai,
                    qty_diproduksi=diproduksi,
                    qty_reject=reject,
                    qty_diterima_gudang_jadi=diterima,
                    petugas_gudang_jadi=petugas,
                    pengirim=baris["penanggung_jawab_produksi"],
                    penerima=penerima_jadi,
                )
            except ValueError as err:
                st.error(str(err))
            else:
                ui.set_flash(
                    f"Batch {pilih_selesai} selesai · hasil {hasil['id_hasil']} · "
                    f"surat jalan {hasil['no_surat_jalan']}."
                )
                st.rerun()
