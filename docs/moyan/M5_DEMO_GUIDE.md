# Panduan teknis demo M5 — Kopi Moyan

Panduan ini untuk menjalankan implementasi dan mengumpulkan bukti, bukan isi laporan M5. Baca status aktual di `M5_IMPLEMENTATION_STATUS.md`: **versi M5 belum diuji di Docker pada sesi 30 November karena daemon tidak dapat diakses**. Jangan memperlakukan hasil uji versi mockup sebagai hasil uji versi ini.

## Mulai di sini jika install 3 Desember berakhir dengan 5 errors

Jika percobaan kedua sudah turun menjadi **1 error** pada `Unable to send message, please configure the sender's email address`, tetap ulangi langkah upgrade yang sama setelah patch terbaru. Akun uji kini ber-email sintetis dan memakai notifikasi inbox. Tidak perlu mengisi akun test secara manual karena record test dibuat ulang pada setiap pengujian.

Perbaikan sudah diterapkan pada source. Database clean sudah ada, sehingga gunakan **upgrade `-u`**, bukan reset atau `-i` ulang. Jalankan satu blok per langkah dari PowerShell root repo dan periksa hasil sebelum lanjut.

1. Pastikan layanan database hidup dan cek source lokal:

```powershell
docker compose up -d db
python scripts/moyan/test_local.py
```

2. Upgrade kedua addon dan jalankan tes ulang:

```powershell
docker compose run --rm web odoo -d moyan_m5_clean_k02g05_20261130 -u moyan_operations,moyan_dev_fixture --test-enable --test-tags /moyan_operations --stop-after-init --without-demo=all --dev=xml
```

Segera periksa exit code:

```powershell
$LASTEXITCODE
```

Lanjut hanya jika exit code0 dan ringkasan `0 failed, 0 error(s)`. Jumlah tes bertambah setelah patch. Jika ada error, simpan traceback; jangan mereset database atau melakukan demo seolah tes lulus.

3. Setelah tes lulus, jalankan smoke tanpa menyimpan perubahan:

```powershell
Get-Content -Raw scripts/moyan/smoke_odoo.py | docker compose run --rm -T web odoo shell -d moyan_m5_clean_k02g05_20261130 --no-http --dev=xml
```

Harus ada `PASS` dan exit0. Smoke memerlukan MOY-DEMO-NEW masih draft.

4. Setelah smoke lulus, uji konfirmasi pembayaran dan pembuatan RFQ bersamaan:

```powershell
Get-Content -Raw scripts/moyan/test_concurrent_confirmation.py | docker compose run --rm -T web odoo shell -d moyan_m5_clean_k02g05_20261130 --no-http
```

Harus ada dua keluaran PASS. Harness ini commit record uji tersendiri dalam database disposable, bukan data pengguna.

5. Aktifkan/muat ulang web untuk demo:

```powershell
docker compose up -d web
docker compose restart web
```

Buka `http://localhost:8069/web/database/selector`, pilih `moyan_m5_clean_k02g05_20261130`, login lalu Kopi Moyan. Filter config kini sudah mencantumkan nama clean ini. Siapkan currency/akun/grup pada bagian5 sebelum walkthrough bagian6. Tetap lakukan tes upgrade pada database terpisah di bagian4 sebelum menyatakan jalur upgrade terverifikasi.

## 1. Modul dan lingkungan

Odoo 17 Community + PostgreSQL 16, workflow Compose repo. Pasang berurutan:

1. `moyan_operations` (17.0.2.0.0), dependencies mail/mrp/purchase_stock/web.
2. `moyan_dev_fixture` (DEV ONLY), data sintetis pada manifest `data`, bukan `demo`.
3. Opsional untuk menguji frontend native: `moyan_pos_bridge`, yang memasang dependency `point_of_sale`.

Tidak perlu Starter Cats, Enterprise Preparation Display, Studio, marketplace, koneksi ESB atau bank. Instalasi core tidak membuat akun atau transaksi demo. Fixture tidak membuat akun dengan sandi tetap.

Jalankan dari root repo. Jangan tampilkan `.env`; jangan memakai `docker compose down -v`, menghapus database, atau mengganti `odoo_app` dengan database test.

## 2. Pemeriksaan sebelum runtime

```powershell
git status --short
docker compose ps
python scripts/moyan/test_local.py
```

Jika Docker melaporkan pipe `docker_engine` tidak ditemukan atau access denied, nyalakan Docker Desktop/akses daemon pada mesin Anda terlebih dahulu. Pemeriksaan lokal tidak memerlukan Docker.

### Pastikan nama database belum dipakai

Nama kandidat pekerjaan ini:

- `moyan_m5_clean_k02g05_20261130` — install bersih dan acceptance tests.
- `moyan_m5_upgrade_k02g05_20261130` — upgrade dari source baseline lama.

Keduanya **belum dibuat atau diperiksa terhadap daemon pada sesi implementasi ini**. Periksa dahulu:

```powershell
Get-Content -Raw scripts/moyan/check_database_names.py | docker compose run --rm -T --entrypoint python3 web -
```

Skrip berhenti bila nama ada. Jangan reset database yang ada. Jika benar-benar database disposable pekerjaan ini, gunakan `-u` untuk mengulang tes, atau pilih nama baru dan perbarui target skrip pemeriksaan. Jangan menambahkan database pengguna ke skrip ini.

## 3. Install bersih dan tes Odoo

Setelah pemeriksaan menyatakan nama belum ada:

```powershell
docker compose run --rm web odoo -d moyan_m5_clean_k02g05_20261130 -i moyan_operations,moyan_dev_fixture --test-enable --test-tags /moyan_operations --stop-after-init --without-demo=all --dev=xml
```

Harus exit 0 dan `0 failed, 0 error(s)`. Jika gagal, simpan traceback dan jangan mulai screenshot. Untuk mengulang setelah memperbaiki source pada database disposable yang sama:

```powershell
docker compose run --rm web odoo -d moyan_m5_clean_k02g05_20261130 -u moyan_operations,moyan_dev_fixture --test-enable --test-tags /moyan_operations --stop-after-init --without-demo=all --dev=xml
```

Periksa fixture/view/ACL tanpa menyimpan perubahan smoke:

```powershell
Get-Content -Raw scripts/moyan/smoke_odoo.py | docker compose run --rm -T web odoo shell -d moyan_m5_clean_k02g05_20261130 --no-http --dev=xml
```

Smoke memerlukan `MOY-DEMO-NEW` masih draft; perubahan smoke di-rollback. Setelah transaksi demo dipakai manusia, buat database test baru untuk menjalankan smoke yang membutuhkan kondisi awal tersebut.

### Uji konfirmasi bersamaan

```powershell
Get-Content -Raw scripts/moyan/test_concurrent_confirmation.py | docker compose run --rm -T web odoo shell -d moyan_m5_clean_k02g05_20261130 --no-http
```

Harness memakai dua cursor dan dua thread independen dengan retry serialization seperti service Odoo. Ia **commit data test tersendiri** pada lokasi terpisah di database disposable, tidak mengubah saldo fixture gudang utama. Hasil yang harus diperiksa: satu payment, satu konsumsi 0,40 kg dan stok lokasi test 10,60 kg. Bagian kedua membuat PR yang disetujui lewat akun Gudang/Manager/Finance terpisah, lalu dua request Gudang bersamaan harus menghasilkan satu RFQ. Harness tidak boleh dipakai pada database pengguna.

## 4. Uji upgrade dengan record lama

Source baseline tidak diganti di working tree. Ekspor commit baseline yang sudah diverifikasi:

```powershell
git show --no-patch --oneline 0ce8258
$baselineAddons = python scripts/moyan/snapshot_baseline.py 0ce8258
docker compose run --rm --volume "${baselineAddons}:/mnt/extras-addons" web odoo -d moyan_m5_upgrade_k02g05_20261130 -i moyan_operations,moyan_dev_fixture --stop-after-init --without-demo=all
docker compose run --rm web odoo -d moyan_m5_upgrade_k02g05_20261130 -u moyan_operations,moyan_dev_fixture --stop-after-init --without-demo=all --dev=xml
Get-Content -Raw scripts/moyan/verify_upgrade.py | docker compose run --rm -T web odoo shell -d moyan_m5_upgrade_k02g05_20261130 --no-http
```

Pastikan mount tambahan memang mengganti `/mnt/extras-addons` (lihat log source path dan manifest versi baseline). Bila Docker Desktop tidak dapat bind folder temporary, salin snapshot ke folder lokal khusus dan gunakan path itu. Snapshot hanya source addon, bukan dump atau `.env`.

Harus terjaga: external ID dan record KM-001 lama; flow legacy; **tidak ada konsumsi retroaktif**; PR lama tetap terhubung ke PO; received 6 dari 10; saldo bahan tetap 11. Migration post hanya memetakan state PR dan membatalkan preview format impor lama. Batch simulasi lama yang sudah `done` tetap arsip, tidak diterapkan ulang sebagai impor nyata.

## 5. Menyiapkan browser dan akun peran

Layanan web repo memakai `-d odoo_app`. Odoo membutuhkan `dbfilter` eksplisit agar database test dapat diakses. Untuk demo lokal, tambahkan **nama database test yang benar-benar dibuat** ke regex `dbfilter` pada `config/odoo.conf`, lalu `docker compose restart web`. Jangan menghapus alternatif database lama yang masih dipakai. Filter saat ini dari pekerjaan sebelumnya hanya mengizinkan `odoo_app` dan database screenshot lama; nama M5 baru belum otomatis diizinkan.

Buka `/web/database/selector`, pilih database M5; pastikan benar-benar tercantum. HTTP 200 login saja tidak membuktikan database yang benar. Jangan mengekspos port baru atau membuka server ke internet.

Administrator yang sudah berwenang membuat akun DEV dengan kredensial sementara lewat UI, bukan akun hardcoded pada addon. Isi email sintetis seperti `gudang@moyan.example.invalid`, lalu pilih notifikasi **Handle in Odoo / Inbox** agar chatter native memiliki identitas pengirim tanpa mengirim email eksternal. Ini tidak memerlukan SMTP. Beri hanya grup berikut (tanpa Settings global):

| Akun dev | Grup Kopi Moyan | Tujuan |
|---|---|---|
| Kasir | Petugas Kasir | Pesanan dan pembayaran |
| Bar | Barista — Bar | Hanya item Bar |
| Kitchen | Staf Kitchen | Hanya item Kitchen |
| Checker | Checker — verifikasi | Memastikan seluruh item selesai |
| Service | Service Team — penyerahan | Menyerahkan pesanan siap |
| Gudang | Admin Gudang | Master, PR, receipt, scrap, opname |
| Leader | Bar Department Leader | BOM/resep dan scrap |
| Manager | Store Manager | Review PR |
| Finance | Finance Director | Anggaran dan rekonsiliasi |
| Peninjau | Manajemen Peninjau | Laporan dan audit read-only |
| Konsultan | Konsultan Odoo | Audit read-only dan tindak lanjut insiden |

Grup Production/Checker gabungan yang lama tetap ada untuk kompatibilitas. **Jangan memberi grup gabungan atau beberapa peran saat membuktikan pemisahan wewenang.** Administrator dapat meninjau seluruh layar setelah diberi grup operasional, tetapi screenshot admin bukan bukti ACL tiap peran. Set company currency IDR pada database uji baru sebelum transaksi, dan timezone akun Asia/Jakarta untuk contoh jam WIB. Tidak perlu memberi Stock Manager global hanya agar Gudang dapat menerapkan opname kustom; aksi itu mengelevasi operasi inventory yang sudah divalidasi saja.

## 6. Data awal dan urutan demo utama

Fixture install bersih: Susu (kg), saldo **5 + receipt 6 = 11 kg**; BOM Kopi Susu 0,20 kg per porsi, Roti 0,05 kg; ambang native 8 kg; PO fixture pesan 10/received6/backorder4. Nomor KM-001–KM-005 adalah **legacy**. Jangan memakainya sebagai bukti pemotongan baru. Pesanan baru `MOY-DEMO-NEW`, pager21, dua Kopi Susu, cash50000, masih draft. Tidak ada konsumsi sampai dibayar.

### A. Pembayaran dan FR-07

1. Gudang buka saldo Susu di gudang utama; ambil bukti **11 kg**.
2. Kasir buka MOY-DEMO-NEW, pastikan flow integrated, dua porsi Kopi, pager21, nominal50000.
3. Sebelum ada payment request, coba nominal49999 lalu50001: keduanya ditolak uang pas. Kembalikan50000.
4. Klik Ajukan / konfirmasi tunai. Harus confirmed, ada waktu/reference/payment record, consumption0,40 kg, stock.move done dari lokasi gudang ke Production, saldo **10,60 kg**.
5. Klik ulang: tetap satu pembayaran dan satu konsumsi; gunakan harness untuk bukti dua konfirmasi bersamaan.
6. Cetak Struk: QWeb PDF berisi nomor, waktu, pager, item, total, metode. PDF memerlukan wkhtmltopdf yang tersedia dalam image Odoo; rendering belum diverifikasi pada sesi implementasi.
7. Buat pesanan baru dengan pager lain dan metode QRIS/debit. Klik Ajukan → pending; belum antrean dan saldo belum berubah. Klik SIMULASI gagal → failed; tidak ada struk lunas. Ajukan lagi → SIMULASI konfirmasi penyedia → confirmed, baru antrean/konsumsi. Jangan mengubah item/nominal setelah permintaan dibuat.

### B. Bar, Kitchen dan Checker — dua sesi

Buat pesanan baru berisi Kopi dan Roti. Setelah confirmed, buka antrean di dua browser/context berbeda. Bar hanya melihat Bar, Kitchen hanya Kitchen; Checker melihat gabungan. List refresh otomatis paling lambat sekitar5 detik saat tab aktif. Form item tidak auto-reload agar tidak mengganggu aksi; kembali ke list setelah selesai.

Bar Mulai → Selesai, sementara Kitchen belum selesai: Checker mencoba Siap harus ditolak. Selesaikan Kitchen, Checker verifikasi dan panggil pager **manual**. Service Serahkan; timestamp dan user pelaksana terisi. Verifier tidak boleh menyerahkan; grup checker legacy gabungan tetap bisa.

Untuk tes browser otomatis, gunakan Playwright Test yang telah dipasang pada lingkungan pengujian, kredensial sementara dari environment `MOYAN_TEST_LOGIN` / `MOYAN_TEST_PASSWORD`, `MOYAN_TEST_DB` berawalan `moyan_m5_`, dan opsional `MOYAN_TEST_URL`. Siapkan satu item confirmed/waiting dan akun test gabungan Cashier+Production (untuk uji refresh saja). Jalankan:

```powershell
npx playwright test tests/moyan/queue.spec.js --workers=1
```

Test membuka dua context autentikasi, mengubah state lewat RPC context pertama, lalu memeriksa context kedua berubah tanpa reload. Jangan gunakan akun test gabungan ini untuk bukti isolasi Bar/Kitchen.

### C. Stok minimum dan pengadaan

Gunakan database/lokasi demo terpisah dari A jika ingin mempertahankan bukti 11→10,60. Catat saldo11,8,5 melalui **Opname & Koreksi** secara berurutan lalu Periksa ambang pada Stok Minimum: 11 tidak alert, **8 dan5 alert**. Akun Gudang aktif diperlukan agar activity punya penerima. Klik pemeriksaan berulang: tidak muncul activity identik baru. Jika saldo pulih >8, alert di-rearm; pemeriksaan berikutnya dapat membuat siklus baru.

Stok Minimum → Susun PR → isi jumlah10, pemasok, biaya20000/unit, leadtime. Gudang Ajukan → Manager Setujui → Finance isi anggaran. Anggaran<200000 ditolak; cukup → Setujui anggaran. Kembali Gudang → Buat RFQ. Klik lagi tidak membuat RFQ kedua. Buka RFQ → Confirm Order native → status PR PO. Rincian RFQ terkait PR terkunci; revisi kebutuhan memakai PR baru. Jika pajak native menaikkan total di atas budget, RFQ ditolak; jangan bypass persetujuan.

PO fixture sudah punya receipt6/backorder4. Ambil keadaan sebagian dahulu. Pada backorder isi actual4 lalu Validate native; PO menjadi lengkap. Jangan memasukkan jumlah dipesan10 lagi pada backorder4.

### D. Scrap, opname, impor

Pakai kondisi awal terpisah: jangan menjalankan scrap/opname dan mengharapkan stok tetap11 untuk A. Scrap native0,5 dengan alasan. Opname kustom: isi fisik, Catat → saldo belum berubah, nilai/persen selisih terlihat; Terapkan koreksi native → stok berubah. Jika ada mutasi di antara catat/apply, sistem meminta hitung baru. Basis sistem0/fisik nonnol ditandai N/A, bukan infinity.

Impor CSV: pilih jenis, source stabil, lokasi jika saldo, isi CSV contoh dari `docs/moyan/examples/`. Preview/validasi → perbaiki baris invalid → Apply atomik. Baris identik pernah diimpor dilewati; identitas sama dengan nilai berbeda ditolak. Menu impor belum tersedia sampai BOM disiapkan dan master diaktifkan. Saldo awal memakai nilai fisik absolut. Arsip historis muncul di menu Arsip Historis dan **tidak** menjadi order/antrean/konsumsi.

### E. Laporan, rekonsiliasi dan audit

Filter laporan pada waktu konfirmasi transaksi **yang baru dibuat**, bukan tanggal fixture legacy. Pivot order untuk total/KPI per order; Penjualan per Menu untuk item. Ekspor CSV/XLSX → tentukan rentang tanggal lokal, Ringkasan jam/hari/menu/metode → unduh. CSV item memuat duration order berulang; jangan menjumlahkan duration item sebagai duration order.

Untuk rekonsiliasi gunakan reference SIM-... actual dari payment baru, tanggal konfirmasi lokal, metode, nilai tepat. Impor pembanding sintetis → Cocokkan: nilai tepat matched, beda difference, referensi tidak ada missing, referensi ganda duplicate. Mengubah sumber harus menghapus hasil lama. Tampilkan siapa/kapan memeriksa. Tidak ada bank terhubung.

Audit Sistem → lihat actual user pada pembayaran, stok/approval/login/master/akses. Peninjau tidak dapat edit/delete audit. Insiden manual berada di menu lain. Login tetap native; pengelolaan akun hanya administrator berwenang.

## 7. POS Community opsional

Pasang `moyan_pos_bridge` pada database test, lalu buka Konfigurasi POS Bridge (Administrator) → aktifkan checkbox pada config POS. Akun Kasir harus juga mendapat hak POS native. Konfigurasikan session, payment method dan accounting native sesuai kebutuhan Odoo; ini tidak diisi secara diam-diam oleh core. Gunakan menu tersedia di POS, tanpa pajak/diskon/kombo/refund dan harga sama master. Metode elektronik harus bernama QRIS SIMULASI atau DEBIT SIMULASI dan bukan payment terminal eksternal.

ProductScreen → tombol Pager → isi01–99 → payment tepat total → validasi online. Struk native menampilkan pager. Setelah sinkronisasi, pos.order harus berelasi ke satu moyan.order; backend memotong BOM dan memunculkan antrean. Validasi bridge adalah simulasi konfirmasi elektronik, bukan callback bank. Jika stok gagal, sinkronisasi harus ditolak; **uji kasus kegagalan ini dan retry sebelum menyatakan native POS terverifikasi**. Jangan menerima pesanan offline untuk skenario yang membutuhkan jaminan stok.

## 8. Bukti yang diserahkan ke penulis laporan

Ikuti `SCREENSHOT_ROUTES.md` untuk F-ID/FR/UC, kode gambar, peran, dan keadaan awal/akhir. Sertakan log exit/result test, nomor dokumen, screenshot sebelum/sesudah, dan batas integrasi. Jangan menyertakan sandi/token, data asli atau dump dalam Git. Jika Docker/test gagal, status harus tetap “belum terverifikasi”; perbaiki dan jalankan ulang sebelum menyatakan lulus. Tidak ada isi laporan M5 yang ditulis oleh panduan ini.
