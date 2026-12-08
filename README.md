# SiPengadaan — prototipe aplikasi pengadaan bahan baku

Prototipe aplikasi pencatatan pengadaan bahan baku untuk industri pengolahan ikan
tenggiri (pempek & otak-otak), dibuat dari file
`data_dummy_pengadaan_bahan_baku_manufaktur.xlsx` (PBL Sistem Informasi Agribisnis 2026).

Tiga peran pengguna sesuai file sumber: **gudang bahan baku**, **produksi**, dan
**gudang jadi**, ditambah **dashboard** untuk memantau semua proses.

## Membuka di laptop mana saja

Aplikasi ini mandiri: seluruh kode, data contoh, dan pengaturan ada di dalam satu folder.
Syarat di laptop tujuan: **Python 3.10+** (Windows/macOS/Linux).

### 1. Di laptop ini

Dobel klik **`Jalankan Aplikasi.bat`** (Windows). Pertama kali dijalankan, file ini
membuat lingkungan aplikasi sendiri dan memasang paket yang dibutuhkan, lalu
membuka browser otomatis.

Dari terminal (semua sistem operasi):

```powershell
python app.py            # Windows
tidak perlu: pip install -r requirements.txt   (sudah otomatis oleh launcher)
```

```bash
./jalankan.sh            # macOS / Linux (sekali: chmod +x jalankan.sh)
```

### 2. Di laptop lain (salin folder)

1. Salin/ZIP seluruh folder aplikasi (termasuk folder `data/`).
2. Di laptop tujuan, dobel klik **`Jalankan Aplikasi.bat`** (atau `./jalankan.sh`).
3. Launcher memeriksa Python, membuat `.venv` baru, memasang paket, lalu menjalankan
   aplikasi di port kosong (8501, 8502, …) dan membuka browser.

Tanpa internet di laptop tujuan: jalankan **`siapkan_offline.bat`** sekali di laptop
yang ada internet — folder `wheels/` akan ikut tersalin, dan launcher otomatis
memasang paket dari folder itu.

Catatan: `.venv` bersifat khusus mesin. Bila folder disalin, launcher mendeteksinya
dan membuat ulang dengan sendirinya, jadi aman.

### 3. Dibuka dari laptop lain lewat Wi-Fi yang sama

```powershell
python app.py --lan
```

Launcher menampilkan alamat seperti `http://192.168.1.10:8501`; laptop lain cukup
membuka alamat itu di browser (izinkan akses saat Windows menanyakan firewall).

### 4. Online (opsional)

Folder ini siap diunggah ke GitHub lalu di-deploy di <https://share.streamlit.io>
(entry point: `streamlit_app.py`, dependensi dari `requirements.txt`). Catatan: pada
hosting gratis, file SQLite dapat ter-reset saat aplikasi dibangun ulang.

## Data awal

Data awal diimpor otomatis dari `data/sumber_data.xlsx` ke `data/pengadaan.db`
(SQLite) saat pertama dijalankan. Semua input dari aplikasi tersimpan di database
itu, sehingga dashboard langsung ikut berubah. Tombol **Master data → Data & utilitas
→ Reset data** mengembalikan semuanya ke kondisi awal. Lokasi database bisa diubah
lewat variabel lingkungan `SIPENGADAAN_DB` bila perlu.

## Isi aplikasi

| Halaman | Yang bisa dilakukan |
|---|---|
| **Dashboard** | Kartu KPI (nilai pengadaan, penerimaan, ikan diterima, pack gudang jadi, batch, waste ikan, stok kritis), grafik nilai pengadaan dan pack per bulan, daftar hal yang perlu perhatian, kinerja pemasok. Filter periode & produk ada di sidebar. |
| **Gudang bahan baku** | Daftar penerimaan + catatan sistem (suhu di atas batas, harga menyimpang, bahan ditolak), form penerimaan dengan validasi mutu, posisi stok, lot FIFO dengan umur simpan ikan 4 hari, dan rincian surat jalan gudang → produksi. |
| **Produksi** | Daftar batch + rincian bahan (rencana/keluar/waste/sisa/status), pembuatan batch baru yang otomatis menerbitkan surat jalan dan mengambil bahan FIFO setelah cek stok, input waste & sisa kembali, dan penyelesaian batch (hasil, reject, selisih serah terima). |
| **Gudang jadi** | Stok per produk, produksi vs reject vs stok, daftar hasil produksi dengan selisih serah terima, dan pemantauan kedaluwarsa (90 hari). |
| **Laporan & ekspor** | Pilih periode + sheet yang disertakan, lihat ringkasan indikator, lalu unduh **file Excel berformat** (header berwarna, filter, format Rupiah/persentase, freeze pane). Ada juga ekspor CSV per tabel. |
| **Master data** | Pemasok, bahan, produk, standar pemasok–bahan (grade, suhu maks, toleransi reject, harga acuan), kebutuhan bahan per 100 pack, serta reset data. |

## Aturan bisnis yang diterapkan

- `qty_diterima = qty_dikirim − qty_ditolak`; nilai = qty diterima × harga satuan.
- Rencana kebutuhan bahan = `qty_per_100_pack × target_pack ÷ 100`.
- `waste_persen = waste ÷ bahan keluar`; status **Melebihi standar** bila melebihi
  standar + 2 poin persentase (sama dengan rumus Excel).
- Stok bahan = total masuk − total keluar + sisa yang dikembalikan produksi; status
  **Di bawah minimum** dibandingkan dengan `stok_minimum` tiap bahan.
- Ikan segar hanya diambil dari lot berumur maksimal 4 hari; pengambilan bahan selalu
  FIFO (lot tertua lebih dulu).
- Kedaluwarsa produk = tanggal produksi + masa simpan (90 hari).
- Surat jalan produksi → gudang jadi ditandai **Diterima, ada selisih** bila jumlah
  diterima berbeda dari jumlah yang diserahkan.

## Struktur kode

```
app.py                      # launcher: python app.py [--lan] [--port 8600]
Jalankan Aplikasi.bat       # dobel klik di Windows (setup + jalankan)
jalankan.sh                 # dobel klik / terminal di macOS & Linux
siapkan_offline.bat         # unduh semua paket ke folder wheels/ (untuk laptop tanpa internet)
streamlit_app.py            # navigasi & inisialisasi database
app_pages/dashboard.py
app_pages/gudang_bahan_baku.py
app_pages/produksi.py
app_pages/gudang_jadi.py
app_pages/laporan.py        # laporan & ekspor Excel
app_pages/master_data.py
core/db.py                  # SQLite: skema, impor Excel, reset
core/calc.py                # semua angka turunan & aturan bisnis
core/actions.py             # aksi tulis: penerimaan, batch, waste, hasil
core/export.py              # pembuat file Excel berformat
core/ui.py                  # format angka Indonesia, kartu KPI, pesan
.streamlit/config.toml      # tema sederhana: warna hijau, radius, font
data/sumber_data.xlsx       # data awal (ikut tersalin)
data/pengadaan.db           # database kerja (dibuat otomatis)
tools/uji_ekspor.py         # uji file Excel: sheet, format, angka
tools/verifikasi.py         # cocokkan angka app dengan sheet `ringkasan`
tools/uji_alur.py           # uji alur penerimaan → batch → waste → selesai
tools/uji_halaman.py        # pastikan semua halaman tampil tanpa error
tools/uji_antarmuka.py      # uji tombol simpan lewat AppTest
```

## Catatan

- Seluruh nama, harga, dan jumlah berasal dari data simulasi; jangan dipakai sebagai
  data nyata.
- Vanilla Streamlit + SQLite, tanpa layanan eksternal, jadi bisa dijalankan di laptop
  mana pun untuk demo PBL.
- Penjualan produk jadi belum termasuk lingkup (sama seperti file sumber).
