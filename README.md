# Simulasi CAT CPNS

Aplikasi web statis untuk simulasi ujian CAT CPNS (TWK, TIU, TKP). Pengguna mengisi **nama**, memilih **paket soal**, lalu mengerjakan ujian dengan timer, penanda ragu-ragu, navigasi nomor soal, dan halaman hasil beserta review jawaban yang belum maksimal.

Tidak ada backend, login, PIN, maupun enkripsi. Seluruh soal dibaca langsung dari file JSON lokal. Aturan penilaian (durasi, jumlah soal, ambang batas) bersumber dari `ambang_batas.json`, sedangkan aturan pembuatan paket baru dijelaskan di `aturan.md`.

## Struktur proyek

```
CAT-CPNS/
├── public/                  # semua file aplikasi siap saji
│   ├── index.html
│   ├── style.css
│   ├── js/                  # main.js, package.js, state.js, ui.js, result.js, utils.js, theme.js
│   ├── ambang_batas.json    # durasi, jumlah soal, skor, dan ambang batas per subtes
│   ├── data/paket_lawas/    # paket lama paket_1 … paket_18
│   ├── tes/                 # paket tes
│   └── baru/                # paket baru: index.json + paket_1, paket_2, …
├── mentah/                  # bank soal mentah (sumber paket baru, tidak disajikan)
├── tools/                   # make_package.py, build_index.py, validate.py, tkp_skor.json
├── aturan.md                # acuan pembuatan & pemeliharaan paket baru
├── server.js                # server statis, hanya melayani isi public/
└── README.md
```

## Cara menjalankan

Aplikasi memakai ES module dan `fetch`, jadi **tidak bisa dibuka langsung dengan `file://`**. Jalankan lewat HTTP server dari dalam folder `public/`:

```bash
cd public && python3 -m http.server 8000
# atau, dari root proyek (hanya melayani public/)
node server.js
```

Lalu buka `http://localhost:8000/index.html` (atau `http://localhost:8005` untuk `server.js`).

Semua path bersifat relatif terhadap halaman. Aturan penilaian dimuat dari `ambang_batas.json` saat ujian dimulai. Jika gagal dimuat, aplikasi memakai nilai default di `js/state.js`.

## Dropdown paket

`js/package.js` mengisi dropdown dari `PACKAGE_GROUPS`:

- **Lawas** → `data/paket_lawas/paket_N`, label `lawas_N`
- **Baru** → `baru/paket_N`, label `baru_N`

Nilai opsi berisi path folder lengkap (mis. `data/paket_lawas/paket_3`, `baru/paket_1`) dan dipakai langsung oleh `js/main.js`. Setelah menambah paket baru di `baru/`, naikkan `count` grup `Baru` di `js/package.js`.

## Format file soal

Setiap file JSON berisi **array of object**. Satu object = satu soal.

| Field | Wajib | Keterangan |
|---|---|---|
| `kode` | Ya (paket baru) | `id` mentah, mis. `twk-63-01`; dipakai untuk anti-reuse |
| `soal` | Ya | Teks pertanyaan. Boleh mengandung tag HTML sederhana. |
| `opsi` | Ya | Object kunci `A`–`E`. Isinya teks **atau** path gambar berakhiran `.png/.jpg/.jpeg/.gif/.webp`. |
| `gambar` | Tidak | Path gambar soal relatif terhadap halaman, mis. `data/paket_lawas/paket_15/img/1_soal.png`. Kosongkan jika tidak ada. |
| `info.kategori` | Ya | `TWK`, `TIU`, atau `TKP` (sesuai nama file). |
| `info.sub_kategori` | Ya (paket baru) | TWK: `Bahasa Indonesia`; TIU: label materi; TKP: kategori baku. |
| `info.topik` | Ya (paket baru) | Topik/detail materi. |
| `info.jawaban_benar` | Ya untuk TWK/TIU | Huruf opsi yang benar, mis. `"C"`. |
| `info.skor_opsi` | Ya untuk TKP | Object poin 1–5 per opsi A–E; tepat satu opsi bernilai 5. |
| `regenerasi` | Tidak | `true` jika opsi/kunci hasil regenerasi AI. |
| `info.id` | Tidak | Diisi otomatis oleh aplikasi. |

Contoh soal TWK/TIU:

```json
[
  {
    "kode": "twk-63-01",
    "gambar": "",
    "soal": "Teks soal...<br><br>Pertanyaan...",
    "opsi": {
      "A": "Opsi A",
      "B": "Opsi B",
      "C": "Opsi C",
      "D": "Opsi D",
      "E": "Opsi E"
    },
    "info": {
      "kategori": "TWK",
      "sub_kategori": "Bahasa Indonesia",
      "topik": "Kesimpulan Paragraf",
      "jawaban_benar": "B"
    }
  }
]
```

Contoh soal TKP:

```json
[
  {
    "kode": "tkp-81-01",
    "gambar": "",
    "soal": "Teks soal...<br><br>Sikap yang paling tepat adalah ...",
    "opsi": {
      "A": "Opsi A",
      "B": "Opsi B",
      "C": "Opsi C",
      "D": "Opsi D",
      "E": "Opsi E"
    },
    "info": {
      "kategori": "TKP",
      "sub_kategori": "Profesionalisme",
      "topik": "Profesionalisme",
      "skor_opsi": { "A": 3, "B": 4, "C": 5, "D": 1, "E": 2 }
    }
  }
]
```

## Membuat paket baru

Paket baru dibuat dari `mentah/`, mengikuti komposisi di `aturan.md`, dan tidak boleh memakai ulang `kode` yang sudah tercatat di `baru/index.json`.

1. Siapkan skor TKP hasil penilaian AI di `tools/tkp_skor.json` untuk kode yang akan dipilih.
2. Buat paket berikutnya:

```bash
python3 tools/make_package.py            # otomatis paket_N berikutnya
python3 tools/make_package.py --paket 2  # nomor eksplisit
```

3. Bangun ulang indeks:

```bash
python3 tools/build_index.py
```

4. Validasi:

```bash
python3 tools/validate.py
```

`tools/validate.py` memeriksa jumlah soal dari `ambang_batas.json`, kelengkapan opsi, kunci jawaban, skor TKP, komposisi topik, keunikan kode, sinkronisasi index, path gambar, serta paket lawas secara longgar.

## Penilaian

- **TWK & TIU:** benar mendapat poin sesuai `bobot_penilaian` di `ambang_batas.json`; salah/kosong nol.
- **TKP:** jumlah poin `skor_opsi` opsi yang dipilih; kosong nol.
- Kelulusan ditentukan per subtes terhadap `ambang_batas` masing-masing di `ambang_batas.json`; tidak ada ambang batas total.
- Durasi ujian diambil dari `durasi_menit` di `ambang_batas.json`.

## Catatan & troubleshooting

- Semua `data/paket_1` … `data/paket_18` sudah dipindah ke `data/paket_lawas/`; referensi gambar di JSON memakai path `data/paket_lawas/...`.
- Urutan tampil soal selalu **TWK → TIU → TKP**; penomoran `info.id` dibuat otomatis.
- Error `Gagal memuat .../twk.json` → cek nama folder, nama file, dan `count` di `js/package.js`.
- Error parse JSON → cek koma, tanda kutip, dan kurung kurawal.
- Gambar tidak muncul → pastikan path relatif sesuai, file ada, dan ekstensi sesuai.
- Jangan membuka `index.html` dengan `file://` — selalu lewat HTTP server.
