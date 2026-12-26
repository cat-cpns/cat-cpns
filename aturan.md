# Aturan Paket Baru CAT-CPNS

Dokumen ini adalah acuan pembuatan dan pemeliharaan paket soal baru
(`baru/paket_N`) serta pemindahan paket lama ke `data/paket_lawas/`.

---

## 1. Aturan penilaian (sumber: `ambang_batas.json`)

Seluruh paket baru wajib mengikuti aturan SKD CPNS 2026/2027 dari
`ambang_batas.json`:

| Subtes | Jumlah soal | Skor maks | Ambang batas | Penilaian |
|---|---|---|---|---|
| TWK | 30 | 150 | 65 | benar +5, salah/kosong 0 |
| TIU | 35 | 175 | 80 | benar +5, salah/kosong 0 |
| TKP | 45 | 225 | 166 | skala 1–5 per opsi, kosong 0 |
| **Total** | **110** | **550** | — (lulus jika ketiga subtes lolos) | |

- Durasi ujian: **100 menit** (`durasi_menit`).
- Tidak ada ambang batas total; kelulusan ditentukan per subtes.
- Angka di atas tidak boleh di-hardcode ulang di dokumen/script lain:
  validator dan aplikasi membaca `ambang_batas.json`.

---

## 2. Struktur folder

```
CAT-CPNS/
├── public/                    # semua file aplikasi yang siap dipublikasikan
│   ├── index.html
│   ├── style.css
│   ├── js/
│   ├── ambang_batas.json      # aturan penilaian
│   ├── data/
│   │   └── paket_lawas/
│   │       ├── paket_1/ … paket_18/   # paket lama (hasil pindahan)
│   ├── tes/                   # paket tes
│   └── baru/
│       ├── index.json         # indeks kode soal paket baru
│       └── paket_1/
│           ├── twk.json       # 30 soal
│           ├── tiu.json       # 35 soal
│           └── tkp.json       # 45 soal
├── mentah/                    # bank soal mentah (tidak dipublikasikan)
└── tools/
    ├── make_package.py        # seleksi + konversi mentah → paket
    ├── build_index.py         # generate/verifikasi baru/index.json
    └── validate.py            # validasi paket + indeks + ambang_batas.json
```

- Path di atas yang menyebut `baru/`, `data/paket_lawas/`, `tes/`, dan
  `ambang_batas.json` adalah path relatif terhadap halaman, yaitu di dalam
  `public/`. Di disk, letaknya `public/baru/…`, `public/data/paket_lawas/…`,
  `public/tes/…`, dan `public/ambang_batas.json`.
- File di luar `public/` (`mentah/`, `tools/`, dokumen) tidak ikut disajikan.
  `server.js` hanya melayani isi `public/`.

### Pemindahan paket lama

- Semua `data/paket_1` … `data/paket_18` dipindah ke
  `data/paket_lawas/paket_1` … `data/paket_lawas/paket_18` dengan `git mv`.
- `paket_18` (TWK 29, TIU 35, tanpa TKP) ikut dipindah **apa adanya**; tidak
  dilengkapi dan tidak dianggap paket baru.
- Semua referensi gambar `data/paket_N/img/...` di file JSON di-rewrite
  menjadi `data/paket_lawas/paket_N/img/...`.
- Jumlah paket lawas di dropdown: **18**.

---

## 3. Dropdown dan loader aplikasi

- `js/package.js` memakai daftar grup, bukan satu angka `AVAILABLE_PACKAGES`:

  | Grup | Folder | Label opsi | Jumlah |
  |---|---|---|---|
  | Lawas | `data/paket_lawas/paket_N` | `lawas_1` … `lawas_18` | 18 |
  | Baru | `baru/paket_N` | `baru_1` … `baru_N` | sesuai folder |

- Grup ditampilkan sebagai `<optgroup label="Lawas">` dan
  `<optgroup label="Baru">`.
- `option.value` berisi **path folder lengkap** (mis. `data/paket_lawas/paket_3`,
  `baru/paket_1`).
- `js/main.js` memakai nilai opsi langsung: `state.currentPackagePath = paketVal`
  (template `data/paket_${paketVal}` dihapus).
- `js/main.js` memuat `ambang_batas.json` saat mulai ujian dan mengisi
  `CONSTANTS.TEST_DURATION`, `PASS_TWK`, `PASS_TIU`, `PASS_TKP` dari
  `durasi_menit` dan `ambang_batas` tiap subtes; jika gagal dimuat, pakai nilai
  default yang sama.
- `info.id` tetap diisi otomatis 1–110 oleh aplikasi; field `kode` tidak
  diubah aplikasi.

---

## 4. Sumber soal paket baru

- Rujukan global sumber semua soal: `/sdcard/app/soal/instagram/dibimbingadit/`
  (subfolder `TWK/`, `TIU/`, `TKP/`).
- Mentahan aslinya berbentuk gambar (slide JPG di tiap folder); `mentah/`
  berisi hasil ekstraksi teksnya.
- Sumber tunggal untuk pembuatan paket: folder `mentah/` (`twk.json`, `tiu.json`,
  `tkp.json`, dan `tiu_gambar.json` untuk soal figural/tabel bergambar).
- `mentah/tiu_gambar.json` berisi soal TIU bergambar (`materi` = `FIGURAL SERIAL`,
  `DERET TABEL`, `TABEL URUTAN`). Field `gambar` dan `pilihan` A–E berisi path
  crop di `mentah/img/`. Soal figural memakai gambar untuk soal dan semua opsi;
  soal tabel memakai gambar soal saja dengan opsi berupa angka.
- **Dilarang membuat paket baru dari paket lawas** (`data/paket_lawas/`) —
  soal, opsi, maupun pembahasan tidak boleh disalin/diadaptasi dari paket
  lawas. Semua soal paket baru wajib berasal dari `mentah/`.
- Topik dipakai **apa adanya** dari mentah:
  - TWK mentah hanya berisi soal Bahasa Indonesia → `sub_kategori` =
    `"Bahasa Indonesia"`, `topik` mengikuti topik mentah (Kesimpulan Paragraf,
    Ide Pokok/Gagasan Utama, Kalimat Efektif, Tanda Baca/EYD, Kata Baku, dll.).
  - TIU memakai label materi mentah (Taksiran/Estimasi, Kecukupan Data,
    Penalaran Analitis, Kesetaraan Perkalian, Kesetaraan Pembagian,
    Kesetaraan Level Ujian, Memperkuat/Memperlemah Argumen, Hitung Cepat,
    Analogi Verbal).
  - TKP memakai 6 kategori: Profesionalisme, Pelayanan Publik, Sosial Budaya,
    Jejaring Kerja, Adaptasi terhadap Perkembangan TIK, Anti Radikalisme.

### Konversi format mentah → format aplikasi

| Field aplikasi | Asal mentah |
|---|---|
| `kode` | `id` mentah (mis. `twk-63-01`, `tkp-4-01`) |
| `soal` | `soal` (prefix `(TWK · X)` / `(TKP · X)` dibersihkan) + `<br><br>` + `pertanyaan` |
| `opsi` | `pilihan` (A–E) |
| `info.kategori` | sesuai file (`TWK`/`TIU`/`TKP`) |
| `info.sub_kategori` | TWK: `Bahasa Indonesia`; TIU: nama materi mentah; TKP: 6 kategori baku |
| `info.topik` | detail topik dari prefix/judul mentah |
| `info.jawaban_benar` | `jawaban` (khusus TWK/TIU) |
| `info.skor_opsi` | rubrik TKP (lihat bagian 5) |
| `gambar` | `""` bila tidak ada; untuk tabel/soal bergambar lihat aturan crop di bawah |

### Aturan khusus TIU Kecukupan Data

- Teks soal Kecukupan Data wajib dirapikan dengan garis baru: setiap bagian
  `Diketahui:`, `Ditanyakan:`, `Pernyataan (1):`, `Pernyataan (2):`, dan
  `Apakah pernyataan (1) dan (2)` dipisah dengan `<br><br>`.
  Contoh:
  `Diketahui: ...<br><br>Ditanyakan: ...<br><br>Pernyataan (1): ...<br><br>Pernyataan (2): ...<br><br>Apakah pernyataan (1) dan (2) cukup untuk menjawab pertanyaan itu?`
- Tabel yang disebut teks soal ("Perhatikan data pada tabel berikut") **tidak
  boleh hilang**: crop tabel dari slide sumber asli, simpan sebagai PNG di
  folder `img/` paket, lalu tulis path-nya di field `gambar`.
- Setiap gambar tabel wajib mencantumkan rujukan path asli slide sumbernya.
  Contoh crop yang sudah dipakai di `baru/paket_1`:
  - `baru/paket_1/img/114_02_tabel.png` ← crop tabel dari
    `/sdcard/app/soal/instagram/dibimbingadit/TIU/114/02.jpg`
  - `baru/paket_1/img/114_03_tabel.png` ← crop tabel dari
    `/sdcard/app/soal/instagram/dibimbingadit/TIU/114/03.jpg`

### Aturan soal bergambar (hasil crop)

- Soal yang memuat gambar (figural, diagram, grafik, tabel) wajib memakai
  gambar hasil **crop dari slide sumber asli** di
  `/sdcard/app/soal/instagram/dibimbingadit/`. Dilarang menggambar ulang
  dengan AI, membuat ulang sebagai teks, atau menyalin dari paket lawas.
- Crop hanya bagian yang dibutuhkan (strip soal, kotak opsi, tabel, diagram);
  jangan memotong isi gambar, nomor soal, atau label opsi. Rapikan tepi dengan
  latar putih.
- Simpan sebagai PNG di folder `img/` paket, mis. `baru/paket_N/img/` atau
  `tes/img/`. Nama file memuat folder sumber dan nomor soal, mis.
  `120_01_soal.png` dan `120_01_A.png` … `120_01_E.png` (atau
  `114_03_tabel.png` untuk tabel).
- Path gambar ditulis relatif dari root aplikasi di field `gambar` (soal)
  dan di `opsi` A–E bila opsi berupa gambar. Contoh: `tes/tiu.json`
  (`tes/img/120_01_soal.png`, `tes/img/120_01_A.png`, ...).
- Untuk soal figural berurutan: satu gambar untuk strip soal (`..._soal.png`)
  dan satu gambar untuk tiap opsi (`..._A.png` … `..._E.png`).
- Setiap gambar wajib mencantumkan rujukan path asli slide sumbernya, mis.
  `/sdcard/app/soal/instagram/dibimbingadit/TIU/120/01.jpg` (slide memuat strip
  soal dan opsi A–E). Contoh paket: `tes/tiu.json` (folder sumber `TIU/120/`).
- Teks soal tetap ditulis di field `soal` (mis. "Perhatikan urutan gambar
  berikut!" / "Gambar yang tepat untuk mengisi kotak (5) adalah ....");
  gambarnya di field `gambar`/`opsi`.
- File gambar yang dirujuk wajib ada; `tools/validate.py` memeriksa path
  gambar paket baru.

Soal mentah **tidak dibuang** hanya karena opsi jawaban atau kunci
jawabannya tidak lengkap/kosong. Aturan regenerasi:

- Bila opsi sudah lengkap (A–E) dan kunci valid, soal **disalin apa adanya
  dari mentah** — tidak perlu menilai benar/salah isi opsi atau kunci, tidak
  perlu menilai kualitas redaksi, dan tidak boleh mengubah teks/opsi
  (kecuali perbaikan teks rusak berat dari slide sumber asli, lihat bawah).
- Bila `pilihan` tidak lengkap (kurang dari 5 opsi A–E, opsi kosong, atau
  `jawaban` tidak menunjuk opsi yang ada / tidak ada sama sekali), soal tetap
  dipertahankan dengan teks `soal` asli.
- Opsi jawaban yang hilang/tidak valid **diregenerasi oleh AI**:
  - TWK/TIU: AI membuat 5 opsi A–E yang lengkap dan konsisten dengan teks soal,
    menentukan kunci `jawaban_benar` (mempertahankan `jawaban` mentah bila
    masih valid), serta memastikan hanya satu jawaban benar.
  - TKP: AI membuat 5 opsi A–E lengkap beserta `skor_opsi` 1–5 sesuai rubrik
    (tepat satu opsi bernilai 5).
- Soal hasil regenerasi diberi penanda top-level `"regenerasi": true` agar
  mudah diaudit; `kode` tetap memakai `id` mentah.
- Teks soal asli tidak boleh diubah saat regenerasi opsi.

### Teks/soal rusak berat

- Soal dengan teks rusak berat di `mentah/` (angka hilang/tergantikan huruf,
  mis. "Hasil dari AI", kata terpotong, dsb.) **tetap dipakai** — tidak
  dibuang.
- Sebelum dipakai, teks soal, angka, opsi A–E, dan kunci dibaca ulang
  langsung dari slide sumber asli di `/sdcard/app/soal/instagram/dibimbingadit/`
  **oleh AI (membaca gambar secara visual), bukan OCR**.
- Hasil pembacaan ulang AI ditulis ke `soal`/`opsi`/`info.jawaban_benar`;
  perbaiki angka/huruf yang rusak agar sesuai slide asli.
- Setelah diperbaiki, aturan pakai biasa berlaku: opsi lengkap dan kunci
  valid disalin apa adanya.

---

## 5. Komposisi dan kurasi paket baru

### Komposisi baku per paket (110 soal)

**TWK — 30 soal**

| Topik | Jumlah |
|---|---|
| Kesimpulan Paragraf | 6 |
| Ide Pokok / Gagasan Utama | 6 |
| Kalimat Efektif | 6 |
| Tanda Baca (EYD) | 6 |
| Kata Baku | 6 |

**TIU — 35 soal**

| Topik | Jumlah |
|---|---|
| Kecukupan Data | 5 |
| Penalaran Analitis | 5 |
| Kesetaraan Perkalian | 3 |
| Kesetaraan Pembagian | 2 |
| Memperkuat / Memperlemah Argumen | 5 |
| Hitung Cepat | 5 |
| Figural Serial (bergambar) | 5 |
| Tabel (bergambar) | 5 |

> `baru/paket_1` dibuat sebelum soal bergambar dipakai, jadi tetap memakai
> komposisi TIU lama (7 topik × 5). Komposisi lama itu dicatat di
> `TIU_COMPOSITION_PER_PAKET` pada `tools/validate.py`. Paket berikutnya memakai
> tabel di atas. Soal figural/tabel diambil dari `mentah/tiu_gambar.json` dan
> gambarnya disalin ke `baru/paket_N/img/`.

> Topik `TAKSIRAN (ESTIMASI)` di `mentah/tiu.json` dulu tidak dipakai karena
> teks soalnya rusak berat (angka hilang/tergantikan huruf, mis. "Hasil dari
> AI"). Sesuai aturan "Teks/soal rusak berat", topik ini tetap boleh dipakai
> setelah teks dibaca ulang oleh AI langsung dari slide sumber asli (bukan OCR).

**TKP — 45 soal**

| Kategori | Jumlah |
|---|---|
| Profesionalisme | 8 |
| Pelayanan Publik | 8 |
| Sosial Budaya | 7 |
| Jejaring Kerja | 7 |
| Adaptasi terhadap Perkembangan TIK | 8 |
| Anti Radikalisme | 7 |

### Rubrik skor TKP (AI-generated untuk opsi non-terbaik)

`mentah/tkp.json` hanya menyimpan satu jawaban terbaik (`jawaban`) yang
bernilai 5. Skor opsi lainnya (1–4) **di-generate sendiri dengan AI**
mengikuti rubrik:

| Skor | Kriteria |
|---|---|
| 5 | Paling tepat/solutif, paling sesuai tuntutan situasi (wajib = `jawaban` mentah) |
| 4 | Baik, tetapi kurang optimal / kurang lengkap |
| 3 | Cukup / netral |
| 2 | Kurang tepat, pasif, atau menghindari masalah |
| 1 | Tidak tepat atau bertentangan dengan nilai pelayanan |

Ketentuan:
- Setiap TKP punya `skor_opsi` untuk **semua** opsi A–E, masing-masing 1–5.
- Tepat **satu** opsi bernilai 5, dan opsi itu harus sama dengan `jawaban`
  mentah.
- Skor opsi 1–4 ditentukan AI berdasarkan rubrik di atas (bukan acak), dan
  disarankan memakai minimal 3 nilai berbeda per soal.
- Hasil generate AI tetap diperiksa validator (skor lengkap, rentang 1–5,
  tepat satu 5).

---

## 6. Kode soal dan indeks anti-reuse

- Kode soal = `id` mentah (`twk-…`, `tiu-…`, `tkp-…`), disimpan di field
  top-level `kode` pada setiap soal.
- `baru/index.json` hanya mencakup paket baru (lawas tidak dipindai):

```json
{
  "versi": 1,
  "dipakai": {
    "twk-63-01": { "paket": "paket_1", "file": "twk.json", "no": 1 },
    "tkp-4-01":  { "paket": "paket_1", "file": "tkp.json", "no": 91 }
  }
}
```

- `entry` di `baru/index.json` boleh memuat `"regenerasi": true` untuk soal
  yang opsinya hasil generate AI.
- Aturan anti-reuse:
  - Satu `kode` mentah hanya boleh dipakai **satu kali** di seluruh
    `baru/paket_*`.
  - `tools/make_package.py` wajib mengecualikan semua `kode` yang sudah ada di
    `baru/index.json`.
  - `tools/build_index.py` membangun ulang `baru/index.json` dari isi
    `baru/paket_*`; jika ditemukan `kode` duplikat, proses gagal.
- Paket baru berikutnya (`baru/paket_2`, dst.) memakai komposisi baku yang
  sama dan memilih soal yang belum terpakai di indeks.

---

## 7. Validasi

`tools/validate.py` wajib lolos untuk:

**Paket baru (`baru/paket_*`) — ketat**
- JSON valid; berisi array objek.
- Jumlah soal persis sesuai `ambang_batas.json`: TWK 30, TIU 35, TKP 45 (total 110).
- Setiap soal punya `kode`, `soal`, `opsi` A–E lengkap (5 opsi).
- `info.kategori` sesuai nama file.
- TWK/TIU: `info.jawaban_benar` ada di `opsi`; jika `kode` ada di mentah dan
  `jawaban` mentah valid, nilainya harus sama dengan `jawaban` mentah.
- Soal dengan `"regenerasi": true` wajib punya 5 opsi A–E lengkap, satu
  jawaban benar (TWK/TIU) atau `skor_opsi` lengkap (TKP), dan teks `soal`
  sama dengan teks soal mentah aslinya.
- TKP: `info.skor_opsi` lengkap untuk A–E, tiap nilai 1–5, tepat satu bernilai 5;
  opsi bernilai 5 sama dengan `jawaban` mentah.
- `kode` unik di dalam paket dan lintas paket baru.
- `baru/index.json` sinkron dengan isi paket.
- `gambar` kosong atau file gambarnya ada.

**Paket lawas (`data/paket_lawas/*`) — longgar**
- JSON valid, field wajib (`soal`, `opsi`, `info.kategori`, `jawaban_benar`
  atau `skor_opsi`) ada, `jawaban_benar` valid, path gambar ada.
- Jumlah soal tidak dipaksa 110 (paket lama memang bervariasi).

---

## 8. Kriteria selesai pembuatan `baru/paket_1`

1. `data/paket_1..18` sudah pindah ke `data/paket_lawas/` dan 63 path gambar
   sudah di-rewrite.
2. `js/package.js`, `js/main.js`, `js/state.js` mendukung dua grup dan membaca
   `ambang_batas.json`.
3. `baru/paket_1` berisi 30 TWK + 35 TIU + 45 TKP dari `mentah/`, semua soal
   punya `kode`, semua TKP punya `skor_opsi` (opsi terbaik = 5 dari mentah,
   opsi lain 1–4 hasil generate AI sesuai rubrik).
4. `baru/index.json` dibuat dan `tools/validate.py` lolos.
5. `README.md` diperbarui; uji lewat HTTP server: grup Lawas dan Baru tampil,
   `baru_1` bisa dimulai dan menghasilkan skor benar.
