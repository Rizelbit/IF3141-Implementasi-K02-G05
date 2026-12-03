# Status implementasi M5 — Kopi Moyan K02-G05

Tanggal audit: **30 November 2026**. Ini catatan implementasi dan bukti pengujian, bukan isi laporan M5.

## Tindak lanjut log runtime 3 Desember 2026

Log kedua pengguna pukul15:56 menunjukkan kemajuan menjadi **0 failed, 1 error dari 18 post-tests**. Satu error tersisa pada penerimaan parsial: akun Gudang test tidak mempunyai email, sedangkan chatter native Odoo memerlukan identitas email pengirim. Source test/smoke/concurrency kini membuat email sintetis domain `.invalid` dan notifikasi `inbox` untuk semua akun sementara. Operasi penerimaan tetap dijalankan sebagai Gudang; tidak diubah menjadi superuser atau dimatikan chatter-nya. Label state/order_state dan source/source_id juga dibedakan untuk menghilangkan warning duplikat. Hasil Odoo setelah koreksi ini **belum tersedia**, menunggu upgrade + pengujian ulang oleh pengguna.

Pengguna menjalankan install + tests pada `moyan_m5_clean_k02g05_20261130` dan mengirim hasil **0 failed, 5 errors dari 16 post-tests**. Ini belum lulus dan tidak boleh dilanjutkan sebagai bukti demo berhasil. Warning get_resource_path adalah deprecation; Access Denied pada skenario penolakan akses merupakan keluaran tes yang diharapkan.

Perbaikan di working tree setelah log tersebut:

- ACL create/read/write produk template dan variant untuk Gudang/Manager, tanpa unlink atau Settings/Stock Manager global; diperbarui juga di generator. Impor tetap memakai user asli.
- Test assertion memakai satu kelas exception, sesuai helper TransactionCase Odoo 17; precheck pager dan menu invalid memberi ValidationError sebelum insert.
- Produk test pengadaan utama dibuat tanpa supplier tax agar nilai 200000 deterministik. Test pajak terpisah memeriksa 15% →230000. Estimasi PR produksi kini memasukkan pajak pemasok/fiscal position, dan pemeriksaan total RFQ final tetap dipertahankan dalam savepoint.
- Opname mengelevasi hanya pemanggilan apply native ke user sistem setelah role/scope/count/lock diperiksa; audit menyimpan actor asli memakai penanda objek Python yang tidak dapat dipalsukan melalui JSON/RPC. Tes audit actor dan konteks palsu ditambahkan.
- Orderpoint memakai mail.thread + mail.activity.mixin agar activity dapat memanggil message_notify.
- Test pembaca view memakai tools.misc.file_path, menggantikan API deprecated.
- Filter web lokal menambahkan database clean yang sudah dibuat pengguna, tanpa mengubah data database.

Verifikasi setelah patch: **11 tes lokal lulus**, static/XML/ACL dan kompilasi Python lulus. Docker dari lingkungan asisten masih access denied, sehingga **hasil Odoo setelah patch belum tersedia**. Pengguna perlu mengulang `-u moyan_operations,moyan_dev_fixture --test-enable ...` pada database uji yang sama. Tidak perlu reset, install ulang, atau menghapus volume. Panduan urutan recovery ada di M5_DEMO_GUIDE.md.

## Acuan yang benar-benar dibaca

- `IF3141 - Milestone 3 - K02 - G05.pdf`: FR-01–FR-11, terutama halaman PDF 20–28. FR-04 uang pas/konfirmasi/reference; FR-07 konsumsi sekali setelah pembayaran; FR-09 alert inklusif dan pengadaan; FR-10 KPI/CSV/XLSX; FR-11 login, master, koreksi stok dan approval/access audit.
- `IF3141 - Milestone 4 - K02 - G05.pdf`: tabel pemetaan UC pada halaman PDF 38–39, detail skenario halaman 39–47. Distribusi antrean dan konsumsi otomatis adalah efek UC-06, bukan UC tambahan. Checker memanggil pager manual; Service mengonfirmasi penyerahan. UC-16 tetap mensyaratkan otorisasi administrasi.
- `IF3141 - Milestone 5 - K02 - G05.pdf`: 11 halaman, masih berupa template instruksi dan contoh Login F-01. Belum ada pemetaan fitur kelompok yang terisi. Sesuai instruksi pekerjaan ini, **F-01–F-17 mengikuti UC-01–UC-17**; Login adalah F-15. Perbedaan dengan contoh F-01 pada template harus disepakati kelompok sebelum menulis laporan.
- Baseline repo: HEAD `0ce8258` (`feat: add Kopi Moyan workflows and dev fixtures for mockup`). Root/ancestor tidak mempunyai AGENTS.md. Remote origin fork Rizelbit/IF3141-odoo. Perubahan config dan dokumen/panduan/PDF untracked yang sudah ada tidak dihapus.

## Status tiap fitur

“Diimplementasikan” pada tabel berarti kode, view, dan test disiapkan; **bukan** bukti runtime Odoo lulus. Semua baris masih memerlukan instalasi/upgrade dan verifikasi UI karena Docker terblokir pada sesi ini.

| Fitur | UC / FR final | Kondisi baseline | Pekerjaan di working tree | Bukti yang tersedia / pemeriksaan tersisa |
|---|---|---|---|---|
| F-01 Menu dan harga | UC-01 / FR-01 | Field kategori/stasiun/tersedia, tanpa validasi order | Server memilih harga/stasiun/UoM dari master; menu nonaktif/bukan menu/tanpa BOM ditolak; snapshot nama/harga setelah pembayaran | Parse/static lulus; test master/RPC/snapshot tersedia, belum dijalankan Odoo |
| F-02 Resep | UC-02 / FR-02 | BOM native, belum dipakai pembayaran | BOM aktif dipilih per company/variant; explode native; faktor porsi / hasil BOM dan konversi UoM; panduan resep disimpan per item | Test 0,20 kg × 2 dan yield/UoM gram tersedia; runtime belum |
| F-03 Bahan/pemasok | UC-03 / FR-02,09 | Produk dan pemasok native | Konfigurasi ambang tunggal native per bahan/lokasi/company; lead time pemasok dipakai PR; audit master dan konversi | Static/rules lulus; validasi native belum runtime |
| F-04 Impor awal | UC-04 / FR-01,02 | Parser nama;nilai, hanya simulasi | CSV berheader/quoting/nilai/per-row errors; preview/hash; apply atomik; ledger source+kind+source_id+company; menu baru nonaktif sampai diresepkan; saldo via inventory; arsip terpisah | 8 tes parser lokal lulus; tes ORM apply/duplikasi/history tersedia, belum runtime |
| F-05 Pesanan/pager | UC-05 / FR-03 | Nama/pager bebas; harga diketik | Sequence otomatis, pager 01–99; unique index untuk pager aktif baru per gudang/company; validasi scope dan master; field sistem dijaga create/write/RPC | Static lulus; tes konflik/forgery tersedia |
| F-06 Bayar/struk/konsumsi | UC-06 / **FR-04,05,07** | Lunas hanya mengubah status; stok tidak dipotong; teks struk | Cash tepat total; adapter QRIS/debit pending/failed/confirmed; payment record unik; row lock + savepoint; reservasi stock.move native ke Production; consumption snapshot; report QWeb PDF; antrean hanya pesanan paid | Runtime test atomic/idempotence/shortage tersedia; harness dua cursor tersedia; belum dijalankan |
| F-07 Produksi | UC-07 / FR-05,06 | Grup produksi gabungan; refresh manual | Grup Bar/Kitchen baru + rule per stasiun; grup gabungan lama tetap kompatibel; timestamp dan resep; list polling 5 detik | JS syntax diperiksa; Playwright dua sesi tersedia, belum dijalankan |
| F-08 Penyerahan | UC-08 / FR-06 | Checker dan Service gabungan | Grup verifier baru hanya verifikasi; Service hanya penyerahan; waktu dan pengguna disimpan. Grup checker lama tetap gabungan agar tidak mencabut akses diam-diam | Test Bar selesai/Kitchen belum, verifier tidak deliver tersedia |
| F-09 Penerimaan | UC-09 / FR-08,09 | PO/receipt native contoh parsial | Workflow native dipertahankan; PR fulfillment dihitung dari qty_received, partial/backorder/complete | Test receipt6 + backorder4 tersedia; setup fixture tidak dianggap tes baru |
| F-10 Scrap/opname | UC-10 / FR-08 | Menu native, belum ada persentase | Native scrap tetap; form count memisahkan record/apply native adjustment; snapshot saldo; deteksi konflik; variance %, zero basis N/A; hak Gudang tanpa Settings/global Stock Manager | Test scrap dan count terpisah tersedia; API apply native diverifikasi dari source, runtime belum |
| F-11 Alert/PR | UC-11 / FR-09 | Ambang PR duplikat, tanpa alert | Orderpoint native jadi sumber operasional; kondisi saldo ≤ ambang; activity per Gudang; latch deduplikasi dan rearm saat saldo pulih; cron 1 menit, check juga setelah pembayaran; tombol susun PR | Test 11/8/5 dan dedup tersedia; penugasan activity perlu akun Gudang aktif |
| F-12 Approval/RFQ/PO | UC-12 / FR-09,11 | Finance langsung membuat RFQ berstatus approved | Gudang submit → Manager → Finance budget → approved → Gudang RFQ → native Confirm PO; lock PR/unique PO; rincian disetujui terkunci; migrasi relasi lama | Script migration, test kurang anggaran/repeat/partial dan harness RFQ dua cursor tersedia; belum runtime |
| F-13 Laporan | UC-13 / FR-10 | Pivot order legacy sederhana | Confirmed baru saja; pivot hari/metode/menu; wizard ringkasan jam lokal/hari/menu/metode; export CSV/XLSX detail dan opname; duration transaksi vs produksi terpisah | Test cocok sumber CSV tersedia; XLSX/PDF rendering belum runtime |
| F-14 Rekonsiliasi | UC-14 / FR-10 | Pilih order manual dan tombol banding | Impor pembanding sintetis; lookup confirmed payment reference/company; cocok nilai+metode+tanggal lokal; selisih/missing/duplicate; sumber diubah/duplikat baru menginvalidasi hasil; pemeriksa/waktu | Test matched/difference/duplicate/missing/invalidation tersedia |
| F-15 Login | UC-15 / FR-11 | Login native tanpa audit kustom | Login native tetap; hook sukses _update_last_login mencatat actual uid tanpa rahasia | Source resmi signature dibaca; login actual pada versi baru belum diuji |
| F-16 Akun/peran | UC-16 / FR-11 | Native Users, grup operasional | Tetap hanya Administrator berwenang; audit perubahan akses/groups; company rules; guard server status/budget/references/PO; staf tidak mewarisi Settings | Test cashier tidak Finance/tidak menaikkan hak dan audit immutability tersedia |
| F-17 Audit/insiden | UC-17 / FR-11 | Insiden manual dianggap audit prototype | Model audit otomatis terpisah read-only untuk reviewer/konsultan; kejadian login, master, UoM, stok, pembayaran, procurement, akses; insiden manual workflow guarded | Test pelaku pembayaran aktual tersedia; audit bukan proteksi terhadap DBA/database superuser |

## POS native: perbedaan dengan baseline dan batas nyata

M3/M4 menyebut Odoo POS serta Preparation Display. Backend tidak boleh diklaim sebagai frontend POS. Addon opsional **`moyan_pos_bridge`** kini menambahkan tombol OWL Pager pada ProductScreen, serialisasi pager ke server/struk, validasi uang pas di PaymentScreen, dan bridge transaksi native yang tersinkron ke alur pembayaran/konsumsi backend yang sama. Core tetap `moyan.order` dan tidak memerlukan bridge untuk demonstrasi utama.

Bridge memerlukan konfigurasi POS `moyan_bridge`, akun dengan hak POS dan Kasir, satu pembayaran, mata uang company, menu/harga master, tanpa pajak/diskon/refund/kombo, serta koneksi server saat validasi stok. Elektronik hanya metode bernama **SIMULASI**; nama yang berisi DEBIT dipetakan debit, lainnya QRIS simulasi. Tidak ada terminal/bank/ESB atau Enterprise Preparation Display. Daftar produksi backend tetap digunakan. POS offline, konflik stock pada sinkronisasi, dan seluruh assets OWL **belum diuji runtime**, sehingga F-05/F-06 versi native tidak dinyatakan terverifikasi.

## Kebijakan integritas dan kompatibilitas

- Transaksi existing memperoleh `flow_version=legacy`. Tidak ada migration hook yang mengonfirmasi pembayaran/mengonsumsi bahan. `payment_status=paid` dipertahankan sebagai label legacy. Struk legacy tetap dapat dibuka, tetapi tidak masuk KPI confirmed baru. Draft legacy juga tidak dipromosikan diam-diam: buat transaksi baru.
- Nomor baru menggunakan sequence MOY/tahun/nomor; partial unique index hanya untuk integrated. Pager 01–99 aktif meliputi draft, paid, ready dan dilepas setelah delivered. Legacy aktif juga diperiksa pada create/edit baru; asumsi per company+gudang, bukan perangkat fisik.
- Lock pesanan/PR + constraint unik melindungi retry; reservasi native memblokir kekurangan stok. Pembayaran gagal/pending tidak masuk antrean. Takaran ingredients harus storable tanpa lot/serial; tracked ingredients ditolak dengan pesan, bukan diproses tanpa traceability.
- Order/item dikunci setelah permintaan pembayaran agar tagihan tidak berubah di tengah pending. Perubahan master setelah confirmed tidak mengubah snapshot nama/harga/resep/nominal. Koreksi memakai dokumen stok terpisah, bukan edit mutasi konsumsi.
- PR lama dengan po_id dipetakan ke rfq/po dari state native tanpa membuat ulang dokumen. Legacy threshold numerik tetap ada sebagai arsip; ambang operasional memakai orderpoint, tidak disinkron dua arah.
- Impor all-or-nothing dalam savepoint: satu error menggagalkan seluruh apply. Reapply identik dilewati; source_id sama berisi beda ditolak. Tidak ada tombol “rollback sebagian”; koreksi setelah commit menggunakan batch/dokumen kompensasi dan audit. Saldo awal adalah **absolute counted quantity**, bukan penambahan.
- CSV detail penjualan hanya confirmed baru; arsip historis dan legacy terpisah agar tidak menghitung transaksi lama tanpa timestamp sah. Durasi transaksi berulang per item dalam export; **jangan menjumlahkan durasi per item menjadi KPI per pesanan**. Pivot order dipakai untuk KPI per pesanan.
- Global company rules untuk model kustom; Bar/Kitchen punya station rules. Grup production/checker lama sengaja tetap gabungan. Akun baru gunakan bar/kitchen/verifier/service terpisah. Native Purchase User masih bisa membuat RFQ independen; persetujuan ini dijamin untuk RFQ yang berelasi PR, bukan larangan procurement di seluruh Odoo.
- Audit melindungi dari pengguna operasional, bukan perubahan database langsung oleh administrator infrastruktur. Log keberhasilan login tercakup; audit kegagalan autentikasi lintas database tetap bergantung log server native.

## Pengujian aktual sesi ini

| Pemeriksaan | Hasil aktual 30-11-2026 |
|---|---|
| `python scripts/moyan/test_local.py` | **11 tes lulus**, parser CSV + generator reproducibility + XML whitespace + static references |
| `python scripts/moyan/check_static.py` | **Lulus**: 3 manifest, assets, referensi internal, ACL 13 model, parse Python/XML. Bukan validasi schema/field/ACL Odoo runtime. |
| `python -m compileall -q ...` | **Lulus**, source Python dapat dikompilasi. |
| `node --check` (queue, POS pager, Playwright spec) | **Lulus** pemeriksaan sintaks JavaScript. Import asset/runtime OWL tidak dieksekusi. |
| Playwright Test package | Tidak tersedia pada module path lokal; test dua sesi **belum dijalankan**. |
| `git diff --check` | Tidak ada error whitespace (Git memberi peringatan normalisasi LF/CRLF). |
| Docker | **Terblokir**: `.docker/config.json: Access is denied`; pipe `docker_engine` tidak ditemukan. Tidak dapat memakai eskalasi pada sesi ini. |
| Instalasi bersih/upgrade Odoo | **Belum dijalankan versi baru**. Database uji baru belum dibuat/diperiksa karena Docker tidak dapat diakses. |
| Odoo workflow/ACL/SQL concurrency/PDF/XLSX | Test source disiapkan; **belum dijalankan**. Hasil 4 tes dari sesi mockup lama bukan bukti M5. |
| POS OWL dan dua sesi antrean | JS/templating statis tersedia; **belum diuji browser**. Playwright test disiapkan. |

Perintah terperinci dan prasyarat ada di `M5_DEMO_GUIDE.md`. Belum ada screenshot/rekaman demo baru. Status ini tidak menyatakan implementasi production-ready atau semua acceptance tests sudah lulus.

## Source API Odoo 17 yang diperiksa

Source lokal `.odoo-src` tidak tersedia dan container tidak dapat dibaca, sehingga memakai repository resmi cabang 17.0:

- [Stock moves](https://github.com/odoo/odoo/blob/17.0/addons/stock/models/stock_move.py): confirm, assign, quantity/picked dan done.
- [BOM](https://github.com/odoo/odoo/blob/17.0/addons/mrp/models/mrp_bom.py): _bom_find mapping dan explode dengan faktor terhadap hasil BOM.
- [Inventory count](https://github.com/odoo/odoo/blob/17.0/addons/stock/models/stock_quant.py): inventory_quantity dan action_apply_inventory yang dapat mengembalikan wizard.
- [Users](https://github.com/odoo/odoo/blob/17.0/odoo/addons/base/models/res_users.py): hook sukses _update_last_login berjalan sebagai user yang diautentikasi.
- [POS order](https://github.com/odoo/odoo/blob/17.0/addons/point_of_sale/models/pos_order.py), [store models](https://github.com/odoo/odoo/blob/17.0/addons/point_of_sale/static/src/app/store/models.js), [PaymentScreen](https://github.com/odoo/odoo/blob/17.0/addons/point_of_sale/static/src/app/screens/payment_screen/payment_screen.js), [ListController](https://github.com/odoo/odoo/blob/17.0/addons/web/static/src/views/list/list_controller.js).

Version image kelompok dapat berbeda patch-level; validasi pada image lokal tetap wajib.
