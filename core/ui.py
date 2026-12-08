"""Komponen tampilan yang dipakai bersama antar halaman."""

from __future__ import annotations

import pandas as pd
import streamlit as st


# ---------------------------------------------------------------------------
# Format angka gaya Indonesia
# ---------------------------------------------------------------------------


def angka(x: float, desimal: int = 0) -> str:
    if x is None or pd.isna(x):
        return "-"
    teks = f"{x:,.{desimal}f}"
    return teks.replace(",", "X").replace(".", ",").replace("X", ".")


def rupiah(x: float) -> str:
    return f"Rp {angka(x, 0)}"


def rupiah_singkat(x: float) -> str:
    if x is None or pd.isna(x):
        return "-"
    if abs(x) >= 1_000_000_000:
        return f"Rp {angka(x / 1_000_000_000, 2)} M"
    if abs(x) >= 1_000_000:
        return f"Rp {angka(x / 1_000_000, 1)} jt"
    return f"Rp {angka(x, 0)}"


def persen(x: float, desimal: int = 1) -> str:
    if x is None or pd.isna(x):
        return "-"
    return f"{angka(x * 100, desimal)}%"


def kg(x: float) -> str:
    return f"{angka(x, 2)} kg"


# ---------------------------------------------------------------------------
# Komponen
# ---------------------------------------------------------------------------


def kartu_kpi(items: list[dict]) -> None:
    """Satu baris kartu KPI yang membungkus otomatis di layar sempit.

    Setiap item: {"label", "value", "delta"?, "help"?, "chart"?, "color"?}
    """
    with st.container(horizontal=True, gap="small"):
        for item in items:
            st.metric(
                item["label"],
                item["value"],
                delta=item.get("delta"),
                delta_color=item.get("color", "normal"),
                help=item.get("help"),
                border=True,
                chart_data=item.get("chart"),
                chart_type=item.get("chart_type", "line"),
            )


# ---------------------------------------------------------------------------
# Pesan sekali tampil
# ---------------------------------------------------------------------------


def set_flash(pesan: str, tipe: str = "success") -> None:
    """Pesan sekali tampil setelah rerun berikutnya."""
    st.session_state["_flash"] = (tipe, pesan)


def tampilkan_flash() -> None:
    item = st.session_state.pop("_flash", None)
    if not item:
        return
    tipe, pesan = item
    getattr(st, tipe)(pesan)
