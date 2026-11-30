# Rute bukti demonstrasi Kopi Moyan — M5

Gunakan setelah install/upgrade dan test pada `M5_DEMO_GUIDE.md`. Semua rute diawali pemilih aplikasi → **Kopi Moyan**, kecuali login dan POS native. Ini checklist bukti, bukan isi laporan M5.

**Status aktual 30 November 2026:** kode baru lulus tes lokal/statis, tetapi Docker tidak dapat diakses. Belum ada screenshot atau klaim UI/ORM M5 lulus. Gambar dari versi mockup sebelumnya tidak membuktikan stok/pembayaran versi baru. `M5_IMPLEMENTATION_STATUS.md` mencatat kondisi awal dan verifikasi per fitur.

Pemetaan F-ID mengikuti UC-ID. M5 PDF masih template dengan contoh Login F-01; kelompok harus menyepakati pemetaan sebelum menulis laporan. Pada implementasi ini Login=F-15. M3 FR-07 dicakup **F-06** sebagai efek pembayaran confirmed.

| F-ID | UC / FR | Layar / jenis aktual | Peran | Rute klik dan contoh | Kondisi sebelum → sesudah | Nama PNG yang disarankan |
|---|---|---|---|---|---|---|
| F-01 | UC-01 / FR-01 | L-01 produk native + ekstensi | Gudang/Manager | Katalog Menu → Kopi Susu | nama/harga25000/stasiunBar/tersedia; perubahan master tercatat audit | L-01_Katalog_Menu.png |
| F-02 | UC-02 / FR-02 | L-02 BOM native | Leader | Resep dan BoM → Kopi Susu | hasil1porsi, Susu0,20kg; lihat juga consumption F-06 | L-02_BOM_Kopi.png |
| F-03 | UC-03 / FR-02,09 | L-03 bahan dan L-04 pemasok native | Gudang | Bahan Baku → Susu (kg); Pemasok → Pemasok Susu Fiktif; Purchase tab supplierinfo | satuan kg, lead2hari, ambangnative8 di Stok Minimum | L-03_Bahan.png; L-04_Pemasok.png |
| F-04 | UC-04 / FR-01,02 | L-05 impor CSV kustom | Gudang; Finance untuk pembanding | Impor CSV → IMP-KM-MENU/OPENING/HISTORY atau buat batch dari examples | draft → preview valid/invalid → apply; hasil nyata; identik dilewati; archive tidak membuat order | L-05a_Preview.png; L-05b_Apply.png; L-05c_Duplikat.png |
| F-05 | UC-05 / FR-03 | L-06 kasir backend | Kasir | Kasir → MOY-DEMO-NEW atau buat pesanan baru | nomor otomatis, pager21, 2Kopi, total50000, draft; konflik pager/produk invalid ditolak | L-06a_Pesanan.png; L-06b_Validasi.png |
| F-06 | UC-06 / **FR-04,05,07** | L-07 pembayaran, L-08 QWeb PDF, L-22 konsumsi native | Kasir; Gudang untuk stok | Kasir → MOY-DEMO-NEW → konfirmasi cash; tab Pemakaian Bahan; Pemakaian Bahan → move; Cetak Struk | 11kg →10,60kg; paymentconfirmed; 2×0,20=0,40kg, move done; retry tidak mengganda; cash49999/50001 ditolak | L-07a_Belum_Bayar.png; L-07b_Confirmed.png; L-08_Struk.png; L-22a_Stok11.png; L-22b_Konsumsi040.png; L-22c_Stok1060.png |
| F-06 | UC-06 / FR-04,05,07 | L-07 elektronik **SIMULASI** | Kasir | Pesanan baru → QRIS/debit → Ajukan → Gagal → Ajukan → Konfirmasi penyedia simulasi | pending/failed: stock/antrean belum berubah dan tidak ada struk; confirmed baru consume | L-07c_Pending.png; L-07d_Failed.png; L-07e_Simulasi_Confirmed.png |
| F-07 | UC-07 / FR-05,06 | L-09 antrean kustom, refresh5detik | Bar/Kitchen terpisah | Antrean Bar/Kitchen → item pesanan confirmed baru | Menunggu → Mulai → Selesai; recipe, waktu dan catatan terlihat; sesi kedua berubah tanpa refresh manual | L-09a_Bar.png; L-09b_Kitchen.png; L-09c_Dua_Sesi.png |
| F-08 | UC-08 / FR-06 | L-10 verifikasi/penyerahan kustom | Checker verifier; Service | Verifikasi & Penyerahan → pesanan Kopi+Roti baru | Bar done/Kitchen waiting: ready ditolak; lengkap→ready pager manual; Service→delivered user/waktu | L-10a_Belum_Lengkap.png; L-10b_Siap.png; L-10c_Diserahkan.png |
| F-09 | UC-09 / FR-08,09 | L-11 receipt/backorder native | Gudang | Purchase Order → Source Document PR-KM-APPROVED → Receipts | PO10 received6/backorder4 → actual4 Validate → complete; jangan mencari PR pada receipt origin yang biasanya nomorPO | L-11a_Parsial6.png; L-11b_Backorder4.png; L-11c_Lengkap.png |
| F-10 | UC-10 / FR-08 | L-12 scrap native; L-13 opname kustom dengan adjustment native | Gudang/Leader(scrap), Gudang(count) | Bahan Terbuang → Susu; Opname & Koreksi → buat count | kondisi terpisah dari F-06; countrecorded belum mengubah stok→apply mengoreksi; variance/basisnol jelas | L-12_Scrap.png; L-13a_Count.png; L-13b_Apply.png |
| F-11 | UC-11 / FR-09 | L-14 stokminimum native + activity + PR kustom | Gudang | Stok Minimum → Susu → Periksa ambang → Susun PR | test lokasi terpisah11 tidakalert,8/5alert; repeated check tidakganda; PR berisi vendor/unit/qty/biaya/lead | L-14a_Ambang.png; L-14b_Activity.png; L-14c_PR.png |
| F-12 | UC-12 / FR-09,11 | L-15 approval kustom; L-16 RFQ/PO native | Gudang→Manager→Finance→Gudang | PR baru atau PR-KM-PENDING/FINANCE; approved → Buat RFQ → Confirm Order | budgetkurang ditolak; approved lengkap berbeda dari rfq dan po; rejected memakai alasan; repeat1PO | L-15a_Manager.png; L-15b_Finance.png; L-15c_Ditolak.png; L-16a_RFQ.png; L-16b_PO.png |
| F-13 | UC-13 / FR-10 | L-17 pivot native/wizard kustom, CSV/XLSX | Peninjau/Gudang/Manager/Finance sesuai akses | Laporan Operasional; Penjualan per Menu; Ekspor CSV/XLSX | periode **waktu pembayaran baru**; ringkasan hari/jam/menu/metode sesuai timezone; export cocok sumber; countvariance terpisah | L-17a_Penjualan.png; L-17b_KPI.png; L-17c_Ekspor.png |
| F-14 | UC-14 / FR-10 | L-18 reconciliation kustom | Finance | Impor CSV jenis Pembanding → ganti contoh reference dengan paymentSIM actual → Rekonsiliasi → Cocokkan | tepatmatched, amountbeda difference, missing, duplicate; edit sumber mereset; actualchecker/time | L-18a_Cocok.png; L-18b_Selisih.png; L-18c_Duplikat.png; L-18d_Missing.png |
| F-15 | UC-15 / FR-11 | L-19 login native + hookaudit | Semua pengguna | Jendela privat → /web/database/selector → pilih DBM5 → login | screenshot form sebelum mengisi; lalu auditlogin useractual; jangan tampilkansandi | L-19_Login.png |
| F-16 | UC-16 / FR-11 | L-20 Users native + grup/rules/guards | Administrator berwenang | Akun & Hak Akses → akunDEV → Access Rights | useraktif/grup; kasir tidakFinance/Settings; Bar tidakKitchen; perubahanakses terekam | L-20a_Akses.png; L-20b_Ditolak.png |
| F-17 | UC-17 / FR-11 | L-21 audit otomatis dan insiden manual terpisah | Peninjau/Konsultan | Audit Sistem → paymentconfirmed/master/stock/pr/login; Laporan Insiden → INC-KM-001 | audit actualuid dan waktu, tanpa edit/delete; insiden open→tindaklanjut→closed | L-21a_Audit.png; L-21b_Insiden.png |
| F-05/06/07 | UC-05/06/07 / FR-03–07 | L-23 frontend POS Community + bridge opsional | Kasir + hakPOS | Aktifkan config bridge → POS ProductScreen → Pager → PaymentScreen → Receipt | satu pembayaran uangpas online, electronicberlabelSIMULASI, sync menghasilkan satu backendorder+konsumsi; belumruntimeverified | L-23a_POS_Pager.png; L-23b_POS_Bayar.png; L-23c_POS_Struk.png |

## Urutan yang menjaga bukti konsisten

1. **Sebelum mutasi:** ambil master/BOM, saldo11, PO10/6/4, draftscrap, countnative11/10 jika masih ada, seluruh recordlegacy.
2. **Transaksi baru:** pakai MOY-DEMO-NEW untuk seri cash2Kopi, pager21, stok11→10,60. Sequence pesanan baru yang dibuat lewat UI berbeda; catat nomor actual, jangan memaksa menjadi nomorfixture.
3. **Produksi:** gunakan pesanan baru Kopi+Roti agar kedua stasiun hadir. Dua Kopi pada F-06 hanya Bar; bukan contoh kelengkapan Kitchen. Catat pager/nomor berbeda bila seri berbeda.
4. **Stok/pengadaan:** pengujian alert11/8/5, scrap dan count dapat mengubah saldo; gunakan DB/lokasi uji terpisah agar tidak merusak bukti awal F-06. Jangan memvalidasi backorder sebelum screenshot6/4.
5. **Impor/laporan/rekonsiliasi:** arsiphistoris tidak masuk confirmedreport. Tanggal lapor mengikuti confirmed_at baru dan timezoneakun. ReferenceSIM pada contohCSV harus diganti dengan referensi actual yang dihasilkan, bukan referencelegacyKM-001.
6. **Hakakses:** tiap peran memakai akun terpisah. Admin dengan semua grup hanya boleh disebut walkthrough tampilan, bukan bukti pemisahan wewenang. Jangan menambahkan grup gabunganlegacy pada akun Bar/Kitchen/Verifier baru.

## Catatan baseline dan batas

- KM-001–KM-005 dipertahankan untuk kompatibilitas; payment_statuspaid adalah **legacy**, tidak memiliki stockconsumptionotomatis. Tidak ada pengurangan retroaktif. Gunakan transaksi integrated baru untuk bukti FR-07.
- QRIS/debit dan pembanding adalah simulasi; tanpa ESB/bank/EDC/pager hardware. Cetak memakai report Odoo, bukan klaim printerfisik sudah tersambung. POSbridge dan pollingdua sesi masih perlu acceptance runtime.
- Screenshotroutes dan DEMOGUIDE adalah alat pengumpulan bukti. Belum ada PNGbaru yang diambil otomatis; laporanM5 belum ditulis.
