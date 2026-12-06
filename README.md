# IF3141 — Sistem Informasi Kopi Moyan (Odoo 17)

Implementasi **Sistem Informasi Kopi Moyan** untuk mata kuliah IF3141 Sistem Informasi — **Milestone 5: Implementasi Sistem Informasi**. Sistem dibangun di atas **Odoo 17 Community + PostgreSQL 16** lewat Docker, dengan modul kustom (`moyan_operations`) sebagai backend operasional gerai kopi: kasir, antrean Bar/Kitchen, persediaan, pengadaan, pelaporan, rekonsiliasi, hak akses, dan audit.

> **Repository:** <https://github.com/Rizelbit/IF3141-odoo>

---

## Tim Penyusun — Kelompok G05 / K02

**Dosen Pengampu:** Muhammad Romadhon Al-ghazali, S.T., MBA

| NIM | Nama |
| --- | --- |
| 13524020 | Stevanus Agustaf Wongso |
| 13524050 | Raysha Erviandika Putra |
| 13524056 | Reinhard Alfonzo Hutabarat |
| 13524119 | Nathanael Shane Bennet |
| 13524134 | Salman Faiz Assidqi |

*Diperbaharui: 06 Desember 2026.*

---

## Tentang Sistem

Kopi Moyan adalah sistem informasi gerai kopi yang mencakup seluruh siklus layanan: dari pengelolaan data master (menu, resep/BOM, bahan baku, pemasok), pencatatan pesanan dan nomor pager, pembayaran dan cetak struk, antrean penyiapan pada stasiun Bar dan Kitchen, verifikasi serta penyerahan pesanan, hingga persediaan, pengadaan (PR → RFQ → PO), pelaporan operasional, rekonsiliasi pembayaran nontunai, dan audit insiden. Setiap fitur dipisahkan berdasarkan peran pengguna melalui *Role-Based Access Control* (RBAC) Odoo, dan aktivitas operasional penting dicatat otomatis pada jejak audit.

Pembayaran elektronik pada demonstrasi memakai penyedia **simulasi** (`QRIS SIMULASI` / `DEBIT SIMULASI`) — tidak ada koneksi ke bank atau penyedia pembayaran nyata. Pemanggilan pager dilakukan secara manual oleh Checker. Bukti layar pada dokumentasi Milestone 5 menggunakan data uji dan tidak menggantikan pengujian menyeluruh sistem.

---

## Cakupan Fitur (F-01 – F-17)

| ID | Fitur | Ringkasan | Modul Utama |
| --- | --- | --- | --- |
| F-01 | Kelola Menu dan Harga | Data master menu: nama, kode, harga jual, stasiun (Bar/Kitchen), ketersediaan. | `moyan_operations` |
| F-02 | Kelola Resep dan BOM | *Bill of Materials* per porsi: bahan, kuantitas, satuan (memakai `mrp`). | `moyan_operations` |
| F-03 | Kelola Bahan Baku dan Pemasok | Master bahan & satuan persediaan, relasi pemasok, harga, waktu tunggu, aturan stok minimum. | `moyan_operations` |
| F-04 | Migrasi dan Inisialisasi Data Awal | Impor CSV (menu, saldo awal, arsip historis) dengan pratinjau, validasi, dan idempotensi sumber. | `moyan_operations` |
| F-05 | Catat Pesanan dan Nomor Pager | Kasir mencatat item, catatan penyiapan, pager; sistem menghitung subtotal/total. | `moyan_operations` (+ `moyan_pos_bridge`) |
| F-06 | Proses Pembayaran dan Cetak Struk | Pembayaran (Pending/Failed/Confirmed), mutasi bahan atomik sesuai BOM, struk PDF. | `moyan_operations` |
| F-07 | Kelola Antrean dan Status Penyiapan | Antrean Bar/Kitchen, status Menunggu→Diproses→Selesai, catat waktu & durasi, refresh 5 detik. | `moyan_operations` |
| F-08 | Verifikasi dan Catat Penyerahan Pesanan | Verifikasi kelengkapan item (ditolak bila belum selesai), Siap diambil, penyerahan oleh Service. | `moyan_operations` |
| F-09 | Catat Penerimaan Bahan Baku | Penerimaan tertaut PO, validasi, *backorder* untuk sisa (memakai `purchase_stock`). | `moyan_operations` |
| F-10 | Catat Bahan Terbuang dan Stok Opname | Scrap/spill + opname: saldo sistem vs fisik, selisih & persentase, koreksi. | `moyan_operations` |
| F-11 | Ajukan Permintaan Pembelian | Peringatan stok minimum, susun PR (bahan, pemasok, jumlah, estimasi, lead time). | `moyan_operations` |
| F-12 | Setujui Pengadaan dan Terbitkan PO | Persetujuan Store Manager + validasi anggaran Finance → RFQ → PO. | `moyan_operations` |
| F-13 | Tinjau Laporan Operasional | Penjualan terkonfirmasi per tanggal/menu/metode, ekspor CSV/XLSX (Asia/Jakarta). | `moyan_operations` |
| F-14 | Rekonsiliasi Pembayaran Nontunai | Cocokkan pembanding CSV dengan pembayaran sumber; selisih, referensi tidak ditemukan/duplikat. | `moyan_operations` |
| F-15 | Masuk ke Sistem | Autentikasi Odoo, sesi sesuai peran. | Odoo native |
| F-16 | Kelola Akun dan Hak Akses | Akun + grup, hak model & record rule, penolakan akses di luar peran. | `moyan_operations` (security) |
| F-17 | Tinjau Audit dan Tangani Insiden | Audit otomatis (pelaku/waktu/objek) + laporan insiden manual (Terbuka→Ditangani). | `moyan_operations` |

Pemetaan lengkap fitur terhadap *Functional Requirements* (FR-01…FR-11) dan *Use Case* (UC-01…UC-17) tersedia pada laporan Milestone 5.

---

## Modul Odoo (addon)

Semua modul kustom berada di `custom_addons/` dan di-mount ke `/mnt/extras-addons`.

| Modul | Versi | Depends | Keterangan |
| --- | --- | --- | --- |
| **`moyan_operations`** | 17.0.2.0.0 | `mail`, `mrp`, `purchase_stock`, `web` | Modul inti aplikasi Kopi Moyan (`application=True`). Kasir, antrean, persediaan, pengadaan, pelaporan, rekonsiliasi, audit. Pasang lebih dulu. |
| `moyan_dev_fixture` | 17.0.2.0.0 | `moyan_operations` | Data sintetis DEV saja (menu demo, saldo awal 11 kg, PO native 10 kg). Pasang pada database sekali pakai setelah core. |
| `moyan_pos_bridge` | 17.0.2.0.0 | `moyan_operations`, `point_of_sale` | Opsional: OWL ProductScreen pager + struk POS + jembatan pesanan POS berbayar ke `moyan.order`. Bukan jalur utama acceptance. |
| `starter_cats` | 17.0.1.0.0 | `base`, `mail` | Modul contoh/template IF3141 (domain kucing) sebagai acuan struktur modul. Bukan bagian Kopi Moyan. |

Versi migrasi upgrade core: **17.0.2.0.0** (lihat `migrations/17.0.2.0.0/`).

---

## Peran Pengguna (RBAC)

Grup didefinisikan di `custom_addons/moyan_operations/security/groups.xml` dengan kategori "Kopi Moyan".

| Grup | Peran | Akses utama |
| --- | --- | --- |
| `group_cashier` | Petugas Kasir | Kasir, catat pesanan & pembayaran. |
| `group_bar` | Barista — Bar | Antrean Bar. |
| `group_kitchen` | Staf Kitchen | Antrean Kitchen. |
| `group_verifier` | Checker — verifikasi | Verifikasi & Penyerahan (verifikasi). |
| `group_service` | Service Team — penyerahan | Penyerahan pesanan. |
| `group_warehouse` | Admin Gudang | Master, pemasok, impor CSV, penerimaan, scrap, opname, stok minimum, PR/PO. |
| `group_leader` | Bar Department Leader | Resep dan BoM. |
| `group_manager` | Store Manager | Persetujuan PR, katalog menu. |
| `group_finance` | Finance Director | Impor CSV rekonsiliasi, PR/PO, pembayaran, rekonsiliasi. |
| `group_reviewer` | Manajemen Peninjau | Laporan, opname, audit, pemakaian bahan. |
| `group_consultant` | Konsultan Odoo | Audit Sistem, Laporan Insiden. |
| `group_reader` | Operational Reference Reader | Baca referensi operasional. |
| `base.group_system` | Administrator | Akun & Hak Akses, Settings. |

Akun operasional **tidak** diberi akses *Settings* agar tetap menjalankan tugas sehari-hari; akses di luar peran ditolak (mis. Petugas Kasir ditolak membuka rekonsiliasi Finance; Bar ditolak membaca item Kitchen).

---

## Prasyarat

- Docker (Docker Desktop di Windows/Mac) dan Git
- Python 3.11 — opsional, hanya untuk lint/IDE (bukan untuk menjalankan Odoo)

---

## Panduan Menjalankan Sistem (Langkah demi Langkah)

Bagian ini adalah jalur reproduksi lengkap dari repositori kosong sampai aplikasi terpakai. Jalankan langkah **berurutan**; setiap langkah memuat perintah, **hasil yang diharapkan**, dan slot screenshot (`docs/screenshots/`). Gambar pada README saat ini masih *placeholder* bertanda merah — timpa dengan tangkapan layar asli saat demo dijalankan (daftar lengkap: [`docs/screenshots/DAFTAR-SCREENSHOT.md`](docs/screenshots/DAFTAR-SCREENSHOT.md)).

### Langkah 1 — Clone repositori

```bash
git clone https://github.com/Rizelbit/IF3141-odoo.git
cd IF3141-odoo
```

**Hasil yang diharapkan:** direktori `IF3141-odoo/` berisi `docker-compose.yml`, `config/`, `custom_addons/`, `docs/`, `scripts/`, `dump/`, `.env.example`, dan `README.md`. Perintah `ls` menampilkan semua folder tersebut, dan `git log --oneline` menampilkan riwayat commit repositori.

<!-- ![Langkah 1 — clone repositori](docs/screenshots/01-clone-repo.png) -->

### Langkah 2 — Konfigurasi lingkungan (.env)

```bash
cp .env.example .env        # Windows (cmd): copy .env.example .env
```

Lalu edit `.env` dan isi nilai berikut:

| Variabel | Nilai default | Wajib diubah? |
| --- | --- | --- |
| `POSTGRES_USER` | `odoo` | Tidak. |
| `POSTGRES_PASSWORD` | `ganti_saya` | **Ya — wajib** diganti sandi baru sebelum `up`. |
| `ODOO_DB_NAME` | `odoo_app` | Tidak (nama database aplikasi; lihat tabel akun demo di bawah). |
| `ODOO_PORT` | `8069` | Hanya bila port 8069 di host sudah terpakai. |

**Hasil yang diharapkan:** file `.env` berisi keempat variabel tanpa nilai kosong. Verifikasi dengan `docker compose config --quiet` — tanpa output berarti valid. Bila `.env` belum dibuat/diisi, `docker compose up` menolak jalan dengan pesan `variable is missing a value`.

<!-- ![Langkah 2 — konfigurasi .env](docs/screenshots/02-konfigurasi-env.png) -->

### Langkah 3 — Menjalankan container

```bash
docker compose up -d
docker compose ps
docker compose logs -f web
```

**Hasil yang diharapkan:**

- `docker compose ps` menampilkan dua layanan: `db` (PostgreSQL 16) berstatus healthy pada healthcheck, dan `web` (Odoo 17) berstatus running.
- Log `web` berakhir pada baris seperti `HTTP Service (odoo) running on 0.0.0.0:8069`, diikuti proses loading modul.
- Pada start pertama Odoo **membuat database `odoo_app` otomatis** (nama dari `ODOO_DB_NAME`) — tunggu ±1–3 menit sampai proses selesai.
- Buka <http://localhost:8069> di browser: halaman login Odoo tampil (bukan halaman error). Bila port 8069 terpakai, ubah `ODOO_PORT` di `.env` lalu `docker compose up -d` ulang.

<!-- ![Langkah 3 — docker compose up](docs/screenshots/03-docker-compose-up.png) -->

### Langkah 4 — Instalasi modul Kopi Moyan

Pasang modul inti + fixture data demo (sekali saja per database):

```bash
docker compose run --rm web odoo -d odoo_app -i moyan_operations,moyan_dev_fixture --stop-after-init
docker compose restart web
```

Gunakan `docker compose run --rm web odoo ...`, **bukan** `exec`: hanya `run` yang melewati entrypoint yang memasang koneksi database dari `.env`.

**Hasil yang diharapkan:**

- Proses instalasi berakhir **tanpa traceback**; log diakhiri `Modules loaded in ...s` lalu exit code 0.
- Setelah `restart web`, login sebagai `admin`: menu **Apps** (hapus filter default, cari "Kopi Moyan" / `moyan_operations`) berstatus **Installed**. Bila modul belum muncul di Apps, aktifkan *Developer Mode* lalu **Apps → Update Apps List**.
- Data demo dari `moyan_dev_fixture` tersedia: menu **Kopi Susu Rp25.000** (stasiun Bar) dan **Roti Panggang Rp20.000** (Kitchen), BOM 0,20 kg / 0,05 kg Susu per porsi, saldo awal Susu **5 + 6 (receipt PO) = 11 kg**, pesanan draft `MOY-DEMO-NEW` (2 Kopi Susu, cash Rp50.000), PR pada berbagai tahap approval, serta PO native 10 kg (6 diterima + 4 backorder).

<!-- ![Langkah 4 — instalasi modul](docs/screenshots/04-instalasi-modul.png) -->

### Langkah 5 — Login

Buka <http://localhost:8069/web/login> (atau lewat `/web/database/selector` bila ada lebih dari satu database, pilih `odoo_app`).

- **Login pertama kali:** `admin` / `admin`, lalu **segera ganti password** melalui menu preferensi (avatar kanan atas) → *Change Password*.
- **Login peran operasional:** gunakan salah satu akun demo pada tabel [Akun Demo per Peran](#akun-demo-per-peran) di bawah (akun dibuat Administrator terlebih dahulu — lihat langkah penyiapannya).
- Jangan pernah menampilkan sandi pada tangkapan layar.

**Hasil yang diharapkan:** dashboard Odoo tampil sesuai peran; daftar aplikasi di layar hanya memuat yang berhak untuk akun tersebut (mis. akun Kasir tidak melihat Settings).

<!-- ![Langkah 5 — login](docs/screenshots/05-login.png) -->

### Langkah 6 — Membuka aplikasi Kopi Moyan

Dari dashboard, pilih aplikasi **Kopi Moyan** (ikon aplikasi; bila tidak terlihat, buka pemilih aplikasi kanan atas).

**Hasil yang diharapkan:**

- Menu utama modul tampil **sesuai peran akun**: Kasir (Petugas Kasir), Antrean Bar (Barista Bar), Antrean Kitchen (Staf Kitchen), Verifikasi & Penyerahan (Checker/Service), Master, Impor CSV, Penerimaan/Scrap/Opname (Admin Gudang), Resep dan BoM (Leader), PR/PO dan approval (Manager/Finance), Laporan Operasional (Peninjau), Audit Sistem dan Laporan Insiden (Peninjau/Konsultan).
- Akses di luar peran ditolak dengan *AccessError* oleh ACL/record rules — ini perilaku yang benar dan menjadi bukti RBAC (F-16).
- Contoh pemeriksaan cepat: sebagai `gudang.demo` buka Master → Susu (kg) — saldo gudang utama 11 kg.

<!-- ![Langkah 6 — buka aplikasi Kopi Moyan](docs/screenshots/06-buka-aplikasi.png) -->

Untuk skenario demonstrasi langkah demi langkah per fitur (urutan bukti F-01–F-17), lanjutkan ke [`docs/moyan/M5_DEMO_GUIDE.md`](docs/moyan/M5_DEMO_GUIDE.md).

---

## Akun Demo per Peran

### Nama database

Semua akun demo dibuat pada database aplikasi **`odoo_app`** — nilai default `ODOO_DB_NAME` di `.env` yang dibuat otomatis pada start pertama (Langkah 3) dan dipakai layanan `web` (`-d odoo_app`). `config/odoo.conf` menfilter database melalui `dbfilter` yang saat ini mengizinkan `odoo_app`, `moyan_test_k02g05_20261114`, dan `moyan_m5_clean_k02g05_20261130`; bila Anda memakai database demo/restore lain, tambahkan namanya ke `dbfilter` lalu `docker compose restart web`. Pastikan memilih database yang benar lewat `/web/database/selector` sebelum membuat akun.

### Tabel akun demo

| Peran | Username | Password demo | Akses utama |
| --- | --- | --- | --- |
| Administrator | `admin` | `admin` → **wajib diganti** saat login pertama | Settings, Akun & Hak Akses, seluruh menu |
| Petugas Kasir | `kasir.demo` | `Moyan2026` | Kasir: catat pesanan, proses pembayaran, cetak struk |
| Barista — Bar | `bar.demo` | `Moyan2026` | Antrean Bar (hanya item stasiun Bar) |
| Staf Kitchen | `kitchen.demo` | `Moyan2026` | Antrean Kitchen (hanya item stasiun Kitchen) |
| Checker — verifikasi | `checker.demo` | `Moyan2026` | Verifikasi kelengkapan pesanan sebelum "Siap" |
| Service Team | `service.demo` | `Moyan2026` | Penyerahan pesanan yang sudah siap |
| Admin Gudang | `gudang.demo` | `Moyan2026` | Master, pemasok, impor CSV, penerimaan, scrap, opname, stok minimum, PR/PO |
| Bar Department Leader | `leader.demo` | `Moyan2026` | Resep dan BoM, scrap |
| Store Manager | `manager.demo` | `Moyan2026` | Persetujuan PR, katalog menu |
| Finance Director | `finance.demo` | `Moyan2026` | Validasi anggaran PR/PO, impor CSV pembanding, rekonsiliasi |
| Manajemen Peninjau | `peninjau.demo` | `Moyan2026` | Laporan operasional, opname, audit (baca saja) |
| Konsultan Odoo | `konsultan.demo` | `Moyan2026` | Audit Sistem dan Laporan Insiden (baca + tindak lanjut insiden) |

> **Penting:** modul dan fixture sengaja **tidak membuat akun dengan sandi tetap** (`No fixed credentials` — lihat `custom_addons/moyan_dev_fixture/README.md`). Kredensial pada tabel di atas adalah **usulan akun demo kelompok** untuk lingkungan development/demo saja; akunnya harus dibuat manual oleh Administrator lewat UI Odoo dengan langkah berikut, dan sandi **tidak boleh dipakai** pada deployment.

### Cara menyiapkan akun demo (dijalankan Administrator di database `odoo_app`)

1. Login sebagai `admin`, buka **Settings → Users & Companies → Users → New**.
2. Isi **Nama** peran (mis. "Petugas Kasir Demo") dan **email sintetis** berdomain `.invalid`, mis. `kasir@moyan.example.invalid` — domain ini menjamin tidak ada email yang benar-benar terkirim.
3. Pada tab *Preferences*, set **Email Notifications / Notification = Handle in Odoo** agar chatter memakai Inbox dan **tidak memerlukan SMTP**, serta **Timezone = Asia/Jakarta** untuk contoh jam WIB.
4. Pada bagian grup, centang **tepat satu grup kategori "Kopi Moyan"** sesuai tabel di atas. Jangan memberi grup gabungan lama (Production/Checker), jangan memberi lebih dari satu peran saat membuktikan pemisahan wewenang, dan jangan memberi *Settings* global pada akun operasional.
5. Tetapkan sandi demo lewat **Action → Change Password** pada form user (mis. `Moyan2026`).
6. Ulangi langkah 1–5 untuk setiap baris tabel. Pastikan **currency perusahaan = IDR** (Settings → Companies) sebelum transaksi demo.
7. Uji login setiap akun (Langkah 5) dan catat penolakan akses di luar peran sebagai bukti RBAC/F-16; akun demo bersifat sementara — hapus setelah demo bila perlu.

---

## Commands

| Keperluan | Perintah |
| --- | --- |
| Mulai | `docker compose up -d` |
| Lihat log | `docker compose logs -f web` |
| Berhenti (data tetap) | `docker compose down` |
| Berhenti dan **MENGHAPUS data** | `docker compose down -v` |
| Setelah mengubah Python | `docker compose restart web` |
| Install modul core+fixture | `docker compose run --rm web odoo -d odoo_app -i moyan_operations,moyan_dev_fixture --stop-after-init` |
| Upgrade modul | `docker compose run --rm web odoo -d odoo_app -u moyan_operations,moyan_dev_fixture --stop-after-init` |
| Test modul | `docker compose run --rm web odoo -d odoo_test -i moyan_operations,moyan_dev_fixture --test-enable --test-tags /moyan_operations --stop-after-init --without-demo=all --dev=xml` |
| Backup database | `./scripts/export_db.sh` (Windows: `scripts\export_db.cmd`) |
| Restore database | `./scripts/import_db.sh` (Windows: `scripts\import_db.cmd`) |

Catatan:

- Gunakan `docker compose run --rm web odoo ...`, bukan `exec`: hanya `run` melewati entrypoint yang memasang koneksi database dari `.env`.
- Perubahan file XML dan Python dimuat ulang otomatis (`--dev=reload,xml`); perubahan model (field baru) tetap perlu **Upgrade modul**.
- Menjalankan test untuk kedua kalinya pada `odoo_test` yang sama: ganti `-i` dengan `-u`.
- Layanan `web` di compose memakai `-d odoo_app`. Untuk mengakses database test, tambahkan nama database test ke regex `dbfilter` pada `config/odoo.conf` lalu `docker compose restart web` — saat ini `dbfilter` mengizinkan `odoo_app`, `moyan_test_k02g05_20261114`, dan `moyan_m5_clean_k02g05_20261130`.
- Backup menyimpan dump database dan filestore ke `dump/` (tidak di-commit). Restore **menimpa** database `ODOO_DB_NAME`; dump harus dipulihkan ke nama database yang sama dengan saat di-export, karena filestore Odoo disimpan per nama database.

---

## Data: XML untuk tim, dump untuk pribadi

- Data awal atau referensi yang dipakai bersama tim (jenis, kategori, konfigurasi) ditulis sebagai **XML** di modul: `data/` (mis. `noupdate="1"`) dan `demo/` untuk data contoh. XML masuk git, bisa di-review, dan hasilnya sama di setiap mesin. Lihat `custom_addons/starter_cats/data/seed_data.xml` dan `custom_addons/moyan_dev_fixture/data/`.
- **Dump database** (`scripts/export_db`) hanya untuk backup pribadi atau memindahkan state sementara. Dump tidak di-commit dan tidak bisa di-review.

---

## Struktur Folder

| Path | Isi |
| --- | --- |
| `custom_addons/moyan_operations/` | Modul inti Kopi Moyan (model, view, security, report, test, migrasi) |
| `custom_addons/moyan_dev_fixture/` | Data sintetis DEV (fixture + business demo) |
| `custom_addons/moyan_pos_bridge/` | Jembatan POS opsional (pager OWL + bridge pesanan) |
| `custom_addons/starter_cats/` | Modul contoh/template IF3141 |
| `config/odoo.conf` | Konfigurasi Odoo untuk development (dbfilter, addons_path) |
| `config/odoo.prod.conf.example` | Contoh konfigurasi deployment (tidak dipakai compose) |
| `docs/moyan/` | Dokumentasi Milestone 5: demo guide, status implementasi, screenshot routes |
| `docs/screenshots/` | Tangkapan layar langkah menjalankan sistem (lihat `DAFTAR-SCREENSHOT.md`) |
| `scripts/` | Skrip backup/restore (`.sh`/`.cmd`) dan utilitas `moyan/` |
| `dump/` | Hasil backup (di-ignore git) |
| `.env.example` | Contoh variabel lingkungan; salin ke `.env` |

Struktur internal `moyan_operations/models/`: `orders.py` (pesanan & pembayaran), `workflow.py` (antrean & verifikasi/penyerahan), `master.py` (menu/bahan/pemasok/BOM), `operations.py` (PR/RFQ/PO & persetujuan), `stock.py` (penerimaan/scrap/opname), `imports.py` (CSV), `reconciliation.py`, `reporting.py`, `audit_hooks.py`, `csv_contract.py`.

---

## Data Demonstrasi

Contoh skenario pada laporan Milestone 5 (data uji dari `moyan_dev_fixture`):

- **Menu:** Kopi Susu Rp25.000 (stasiun Bar); Roti Panggang Rp20.000.
- **BOM:** 1 porsi Kopi Susu = 0,20 kg Susu; 1 porsi Roti Panggang = 0,05 kg Susu.
- **Pesanan** `MOY/2026/000042`, pager 61: 2 Kopi Susu + 1 Roti Panggang = **Rp70.000**.
- **Pembayaran** `QRIS SIMULASI` Rp70.000, referensi `SIM-MOY/2026/000042` → status Confirmed, pesanan Lunas.
- **Pemakaian bahan** (otomatis sesuai BOM): 0,40 kg (2 Kopi Susu) + 0,05 kg (1 Roti Panggang) = **0,45 kg Susu**.
- **Penyiapan:** Bar 00.55.49→00.56.26 (~0,62 mnt); Kitchen 00.59.06→00.59.11 (~0,08 mnt).
- **Penyerahan:** 4 Des 2026 01.01.56 oleh Service Moyan.
- **Pengadaan:** stok minimum demo 8 kg (maks 18 kg); PR 10 kg @ Rp20.000/kg, lead time 2 hari; PO `P00009` 10 kg = dasar Rp200.000 + pajak Rp30.000 = **Rp230.000**.
- **Penerimaan:** `WH/IN/00008` (6 kg) + backorder `WH/IN/00009` (4 kg) → PO Received 10 kg.
- **Scrap** `SP/00005` 1 kg; **Opname** saldo sistem 11 kg vs fisik 10,5 kg → selisih −0,5 kg (−4,55%).
- **Laporan:** total Rp410.000 (tunai Rp150.000 + QRIS SIMULASI Rp260.000), 7 pesanan; Kopi Susu Rp350.000 + Roti Panggang Rp60.000.
- **Rekonsiliasi:** `SIM-MOY/2026/000048` Rp70.000 → Cocok; pembanding Rp69.000 → Selisih −Rp1.000.

---

## Testing

```bash
# Jalankan dari root repo. Jangan memakai docker compose down -v atau menghapus odoo_app.
docker compose run --rm web odoo -d moyan_m5_clean_k02g05_20261130 \
  -i moyan_operations,moyan_dev_fixture \
  --test-enable --test-tags /moyan_operations \
  --stop-after-init --without-demo=all --dev=xml
```

Utilitas pendukung di `scripts/moyan/`: `test_local.py`, `smoke_odoo.py`, `test_concurrent_confirmation.py`, `verify_upgrade.py`, `build_views.py` (regenerasi view/security), `prepare_test_db.py`. Lihat `docs/moyan/M5_DEMO_GUIDE.md` untuk urutan lengkap install → upgrade → acceptance.

---

## Dokumentasi Tambahan

- [Implementasi & status verifikasi](docs/moyan/M5_IMPLEMENTATION_STATUS.md)
- [Panduan install, upgrade, acceptance, & demo](docs/moyan/M5_DEMO_GUIDE.md)
- [Rute screenshot per fitur/UC/FR](docs/moyan/M5_DEMO_GUIDE.md)
- [Daftar screenshot langkah menjalankan sistem](docs/screenshots/DAFTAR-SCREENSHOT.md)
- Contoh CSV impor: `docs/moyan/examples/` (`menu.csv`, `opening.csv`, `history.csv`, `reconciliation.csv`, `invalid.csv`)

---

## IDE dan Lint

Salin source Odoo agar editor bisa autocomplete (hanya file yang dibutuhkan, ±70 MB; folder di-ignore git):

```bash
mkdir .odoo-src
docker compose run --rm -T --no-deps --entrypoint tar web cf - -C /usr/lib/python3/dist-packages --exclude=static --exclude=i18n --exclude=i18n_extra --exclude='l10n_*' --exclude='*.po' --exclude='*.pot' --exclude=demo --exclude=__pycache__ odoo | tar xf - -C .odoo-src
```

Karena `.vscode/` di-ignore, tambahkan sendiri di settings editor, mis. VS Code:

```json
{ "python.analysis.extraPaths": ["./.odoo-src"] }
```

Lint (opsional, perlu Python 3.11):

```bash
python3.11 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pylint --rcfile=.pylintrc custom_addons/moyan_operations
```

---

## Troubleshooting

- **Port 8069 terpakai**: ubah `ODOO_PORT` di `.env`, lalu `docker compose up -d`.
- **Docker belum menyala**: jalankan Docker Desktop / daemon dulu.
- **`variable is missing a value`**: `.env` belum dibuat atau belum diisi.
- **Skrip `.sh` error `Permission denied` atau `\r`**: jalankan `chmod +x scripts/*.sh`; pastikan file memakai LF (`.gitattributes` sudah mengaturnya, clone ulang bila perlu).
- **Windows**: gunakan skrip `.cmd` dari Command Prompt, atau jalankan `.sh` di WSL.
- **Modul tidak muncul di Apps**: aktifkan Developer Mode, lalu **Apps → Update Apps List**.
- **Database test tidak bisa dipilih**: tambahkan nama database ke `dbfilter` di `config/odoo.conf`, lalu `docker compose restart web`.

---

## Keamanan: Development vs Deployment

Konfigurasi di repository ini untuk development lokal: kredensial dari `.env`, database tidak membuka port ke host, dan `admin_passwd` (master password database manager) sengaja tidak diset. Untuk deployment, mulai dari `config/odoo.prod.conf.example` (set `admin_passwd`, `list_db = False`, `proxy_mode`, worker, batas memori) dan jangan memakai `--dev`.

Pembayaran elektronik memakai simulasi (`QRIS SIMULASI` / `DEBIT SIMULASI`); tidak ada koneksi ke bank, ESB, atau penyedia pembayaran nyata. Jangan memasukkan kredensial atau data pembayaran sungguhan.

---

## Kesimpulan

Sistem Informasi Kopi Moyan terimplementasikan secara menyeluruh di atas Odoo 17 Community dan PostgreSQL 16 yang berjalan dalam container Docker, mencakup seluruh cakupan fitur F-01 sampai F-17: data master menu, resep/BOM, bahan baku, dan pemasok; kasir dengan pencatatan pesanan, nomor pager, dan pembayaran yang memicu konsumsi bahan atomik sesuai BOM; antrean penyiapan Bar dan Kitchen; verifikasi dan penyerahan pesanan; persediaan (penerimaan, scrap, opname); pengadaan PR → RFQ → PO dengan persetujuan berjenjang Store Manager dan Finance; pelaporan operasional; rekonsiliasi pembayaran nontunai; RBAC tiga belas grup; serta jejak audit otomatis dan penanganan insiden. Jalur reproduksi kini terdokumentasi penuh pada bagian "Panduan Menjalankan Sistem": clone repositori → konfigurasi `.env` → `docker compose up` → instalasi modul → login → membuka aplikasi; jalur itu dapat diulang siapa pun dalam waktu sekitar sepuluh menit dengan hasil identik karena seluruh data demo berasal dari XML fixture yang masuk git, bukan dari dump pribadi. Pemisahan wewenang tidak hanya dikonfigurasi tetapi juga divalidasi oleh ACL dan record rules, sehingga akses di luar peran benar-benar ditolak oleh sistem, dan pembayaran elektronik berjalan penuh dengan penyedia simulasi tanpa menyentuh bank atau ESB nyata. Dengan demikian, Milestone 5 dapat didemonstrasikan, diverifikasi, dan diuji ulang secara konsisten di mesin siapa pun.

## Saran

Empat hal disarankan untuk melengkapi hasil ini. **Pertama, lengkapi bukti visual:** enam slot screenshot pada `docs/screenshots/` masih placeholder — saat demo berjalan, ambil tangkapan layar asli per langkah (tanpa menampilkan sandi) dan timpa file placeholder, lalu ikuti urutan pengambilan bukti pada `docs/moyan/SCREENSHOT_ROUTES.md` dan `M5_DEMO_GUIDE.md` agar seluruh F-01–F-17 terdokumentasi pada database bersih. **Kedua, terapkan keamanan deployment:** sebelum sistem dipakai di luar development, ganti semua kredensial demo termasuk sandi `admin` dan akun `.demo`, hapus flag `--dev` dari compose, gunakan `config/odoo.prod.conf.example` (set `admin_passwd`, `list_db = False`, `proxy_mode`), dan jangan pernah mengekspos port Odoo langsung ke internet tanpa reverse proxy dan TLS. **Ketiga, kawatir kelola data dan operasional:** jalankan `scripts/export_db.sh` secara rutin ke `dump/` dan simpan salinannya di luar repositori, pastikan timezone akun `Asia/Jakarta` dan currency perusahaan `IDR` di setiap lingkungan demo agar angka laporan konsisten, serta jaga akun demo tetap sementara dan hapus setelah digunakan. **Keempat, lanjutkan pengembangan:** jalankan acceptance runtime untuk jembatan POS (`moyan_pos_bridge`, layar L-23) yang belum terverifikasi, pisahkan database uji dari database demo sesuai panduan testing, dan pertimbangkan CI sederhana (pylint plus test otomatis `--test-tags /moyan_operations` pada setiap push) serta pengujian konkurensi berkala dengan `test_concurrent_confirmation.py` agar regresi terdeteksi sebelum demo.
