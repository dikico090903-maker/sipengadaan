"""Unggah proyek ini ke GitHub tanpa perlu memasang Git.

Memakai GitHub CLI (`gh`) yang sudah login untuk mengambil token, lalu membuat
repository dan mengirim seluruh file lewat GitHub API.

Contoh:
    python tools/unggah_github.py --repo sipengadaan
    python tools/unggah_github.py --repo sipengadaan --private
    python tools/unggah_github.py --repo sipengadaan --pesan "Perbaikan laporan"
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"

# Tidak diunggah: lingkungan Python, cache, database kerja, dan paket offline.
SKIP_DIR = {".venv", "__pycache__", ".git", ".pytest_cache", "wheels"}
SKIP_FILE = {"pengadaan.db", ".DS_Store"}


def perintah_gh(*args: str) -> str:
    hasil = subprocess.run(["gh", *args], capture_output=True, text=True)
    if hasil.returncode != 0:
        sys.exit(
            "Perintah 'gh' gagal. Pastikan GitHub CLI terpasang dan sudah login:\n"
            f"  gh auth login\n\n{hasil.stderr.strip()}"
        )
    return hasil.stdout.strip()


def api(method: str, jalur: str, data: dict | None = None, izinkan_gagal: bool = False) -> dict:
    isi = json.dumps(data).encode() if data is not None else None
    permintaan = urllib.request.Request(
        f"{API}{jalur}",
        data=isi,
        method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "sipengadaan-uploader",
        },
    )
    try:
        with urllib.request.urlopen(permintaan, timeout=60) as balasan:
            return json.loads(balasan.read() or b"{}")
    except urllib.error.HTTPError as galat:
        pesan = galat.read().decode(errors="replace")
        if izinkan_gagal:
            return {"_galat": galat.code, "_pesan": pesan}
        sys.exit(f"GitHub menolak permintaan ({galat.code}): {pesan}")


def kumpulkan_berkas() -> list[Path]:
    berkas = []
    for jalur in ROOT.rglob("*"):
        bagian = set(jalur.relative_to(ROOT).parts)
        if bagian & SKIP_DIR or jalur.name in SKIP_FILE:
            continue
        if jalur.is_file():
            berkas.append(jalur)
    return sorted(berkas)


def main() -> None:
    parser = argparse.ArgumentParser(description="Unggah proyek ke GitHub")
    parser.add_argument("--repo", default="sipengadaan", help="nama repository")
    parser.add_argument("--private", action="store_true", help="jadikan repository privat")
    parser.add_argument("--pesan", default="Prototipe SiPengadaan", help="pesan commit")
    opsi = parser.parse_args()

    global TOKEN
    TOKEN = perintah_gh("auth", "token")
    pemilik = perintah_gh("api", "user", "--jq", ".login")

    print(f"  Akun GitHub : {pemilik}")
    print(f"  Repository  : {opsi.repo} ({'privat' if opsi.private else 'publik'})")

    repositori = api(
        "POST",
        "/user/repos",
        {
            "name": opsi.repo,
            "description": "Prototipe aplikasi pencatatan pengadaan bahan baku manufaktur",
            "private": opsi.private,
            "auto_init": False,
        },
        izinkan_gagal=True,
    )
    if "_galat" in repositori:
        repositori = api(
            "GET", f"/repos/{pemilik}/{opsi.repo}", izinkan_gagal=True
        )
        if "_galat" in repositori:
            sys.exit(
                f"Repository '{opsi.repo}' tidak bisa dibuat atau ditemukan "
                f"(kode {repositori['_galat']}). Coba nama lain lewat --repo."
            )
        print("  Repository sudah ada — memakai yang itu.")
    print(f"  Dibuat      : {repositori['html_url']}")

    # Repository kosong belum punya commit; buat commit awal agar API git bisa dipakai.
    ref = api(
        "GET", f"/repos/{pemilik}/{opsi.repo}/git/ref/heads/main", izinkan_gagal=True
    )
    if "_galat" in ref:
        awal = api("PUT", f"/repos/{pemilik}/{opsi.repo}/contents/.init", {
            "message": "Inisialisasi repository",
            "content": base64.b64encode(b"SiPengadaan").decode(),
        })
        induk = [awal["commit"]["sha"]]
    else:
        induk = [ref["object"]["sha"]]

    berkas = kumpulkan_berkas()
    print(f"  Mengunggah {len(berkas)} berkas…")

    pohon = []
    for nomor, jalur in enumerate(berkas, start=1):
        relatif = jalur.relative_to(ROOT).as_posix()
        isi = base64.b64encode(jalur.read_bytes()).decode()
        blob = api("POST", f"/repos/{pemilik}/{opsi.repo}/git/blobs", {
            "content": isi,
            "encoding": "base64",
        })
        pohon.append({"path": relatif, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"    [{nomor:>2}/{len(berkas)}] {relatif}")

    tree = api("POST", f"/repos/{pemilik}/{opsi.repo}/git/trees", {"tree": pohon})
    commit = api("POST", f"/repos/{pemilik}/{opsi.repo}/git/commits", {
        "message": opsi.pesan,
        "tree": tree["sha"],
        "parents": induk,
    })
    api("PATCH", f"/repos/{pemilik}/{opsi.repo}/git/refs/heads/main", {
        "sha": commit["sha"],
        "force": True,
    })

    print("\n  Selesai.")
    print(f"  Repository : {repositori['html_url']}")
    print(f"  Commit     : {commit['html_url']}")
    print("\n  Langkah berikutnya (deploy):")
    print("   1. Buka https://share.streamlit.io dan masuk dengan GitHub")
    print("   2. Create app → Deploy a public app from GitHub")
    print(f"      Repository: {pemilik}/{opsi.repo} · Branch: main · Main file: streamlit_app.py")
    print("   3. Advanced settings → Python 3.12 → Deploy")


if __name__ == "__main__":
    TOKEN = ""
    main()
