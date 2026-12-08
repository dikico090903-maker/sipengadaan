"""Jalankan SiPengadaan dengan sekali klik.

Contoh:
    python app.py                 # buka di laptop ini (browser terbuka otomatis)
    python app.py --lan           # bisa diakses laptop lain di jaringan yang sama
    python app.py --port 8600     # pilih port sendiri
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APLIKASI = ROOT / "streamlit_app.py"


def port_kosong(mulai: int) -> int:
    for port in range(mulai, mulai + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError(f"Tidak ada port kosong antara {mulai} dan {mulai + 29}.")


def alamat_lan() -> str | None:
    """Alamat IP laptop ini di jaringan lokal (untuk dibuka dari laptop lain)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))  # tidak mengirim data, hanya cari IP lokal
            return sock.getsockname()[0]
    except OSError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="SiPengadaan — pengadaan bahan baku")
    parser.add_argument("--port", type=int, default=8501, help="port awal (default 8501)")
    parser.add_argument(
        "--lan",
        action="store_true",
        help="izinkan diakses dari laptop lain di jaringan yang sama",
    )
    parser.add_argument("--no-browser", action="store_true", help="jangan buka browser")
    opsi = parser.parse_args()

    if not APLIKASI.exists():
        sys.exit(f"File {APLIKASI.name} tidak ditemukan di {ROOT}")

    port = port_kosong(opsi.port)
    alamat = f"http://localhost:{port}"

    print(f"\n  SiPengadaan berjalan di {alamat}")
    if opsi.lan:
        ip = alamat_lan()
        if ip:
            print(f"  Laptop lain di jaringan yang sama: http://{ip}:{port}")
        print("  (Izinkan akses jaringan bila Windows menampilkan konfirmasi firewall.)")
    print("  Tekan Ctrl+C atau tutup jendela ini untuk menghentikan aplikasi.\n")

    if not opsi.no_browser:
        threading.Timer(2.5, lambda: webbrowser.open(alamat)).start()

    from streamlit import config
    from streamlit.web import bootstrap

    config.set_option("server.port", port)
    config.set_option("server.headless", True)
    config.set_option("server.address", "0.0.0.0" if opsi.lan else "localhost")
    config.set_option("browser.gatherUsageStats", False)

    bootstrap.run(str(APLIKASI), False, [], {"server.port": port})


if __name__ == "__main__":
    main()
