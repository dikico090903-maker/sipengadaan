"""Prototipe aplikasi pencatatan pengadaan bahan baku manufaktur.

Cara menjalankan tersingkat:  python app.py   (browser terbuka otomatis)
Alternatif:                   streamlit run streamlit_app.py
"""

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

st.set_page_config(
    page_title="SiPengadaan · Pengadaan bahan baku",
    page_icon=":material/warehouse:",
    layout="wide",
)

from core import db  # noqa: E402  (setelah set_page_config)

db.siapkan_database()

navigasi = st.navigation(
    {
        "Ringkasan": [
            st.Page(
                "app_pages/dashboard.py",
                title="Dashboard",
                icon=":material/space_dashboard:",
                default=True,
            ),
        ],
        "Operasional": [
            st.Page(
                "app_pages/gudang_bahan_baku.py",
                title="Gudang bahan baku",
                icon=":material/warehouse:",
            ),
            st.Page(
                "app_pages/produksi.py",
                title="Produksi",
                icon=":material/precision_manufacturing:",
            ),
            st.Page(
                "app_pages/gudang_jadi.py",
                title="Gudang jadi",
                icon=":material/inventory_2:",
            ),
        ],
        "Laporan": [
            st.Page(
                "app_pages/laporan.py",
                title="Laporan & ekspor",
                icon=":material/table_view:",
            ),
        ],
        "Referensi": [
            st.Page(
                "app_pages/master_data.py",
                title="Master data",
                icon=":material/database:",
            ),
        ],
    }
)

navigasi.run()

st.sidebar.caption(
    "SiPengadaan v1.1 · prototipe PBL Sistem Informasi Agribisnis 2026 · data simulasi"
)
