# Panduan deploy ke GitHub Pages

Tujuan: hanya isi `public/` yang tayang di GitHub Pages. `mentah/` dan `tools/`
tidak diunggah.

Isi `public/`: `index.html`, `style.css`, `js/`, `ambang_batas.json`,
`data/paket_lawas/`, `tes/`, `baru/`.
Workflow `.github/workflows/pages.yml` sudah mengunggah `public/` saja.

---

## 0. Diagnosis kesiapan dulu (wajib, sebelum apa pun)

Prompt di bawah memerintahkan cek ini lebih dulu. Jalankan satu per satu dan
tulis hasilnya sebelum lanjut:

| Cek | Perintah | Hasil yang diharapkan | Jika gagal |
|---|---|---|---|
| Folder proyek terlihat | `pwd` lalu `ls public/index.html` | path berakhiran `CAT-CPNS` dan file ada | Folder belum dibuka di workspace. **File → Open Folder** ke folder proyek, bukan ke subfolder. Copilot hanya bisa membaca file di workspace. |
| Terminal tersedia | `git --version` | `git version 2.x` | Copilot tanpa terminal (mode chat biasa) tidak bisa push. Pakai **Agent mode** atau terminal manual. |
| Repo lokal utuh | `git log -1 --oneline` | `ce90c36 Pusatkan file aplikasi…` | Clone ulang atau commit ulang. |
| Remote | `git remote -v` | alamat repo **baru** | `git remote set-url origin https://github.com/USERNAME/CAT_CPNS.git` |
| Akun GitHub aktif | `gh auth status` | login sebagai `USERNAME` | `gh auth login` → **GitHub.com** → **HTTPS** → login lewat browser. Kalau `gh` tidak ada, cek `git config --get credential.helper` dan pastikan push meminta token akun baru. |
| Izin buat repo | `gh repo view USERNAME/CAT_CPNS` | error "not found" wajar untuk repo baru | Butuh scope `repo` dan `workflow`. |

Aturan berhenti: kalau **folder proyek** atau **akun GitHub yang benar** belum
siap, jangan lanjut. Laporkan cek mana yang gagal dan minta pengguna
memperbaikinya. Jangan membuat repo di akun yang salah.

---

## 1. Prompt untuk Copilot (Agent mode) / AI di editor

Ganti `USERNAME` dengan nama akun GitHub baru sebelum menempel.

```
Proyek: web statis "CAT-CPNS" di folder ini.
Isi yang boleh dipublikasikan: folder public/ (index.html, style.css, js/,
ambang_batas.json, data/paket_lawas/, tes/, baru/).
Folder mentah/ dan tools/ TIDAK boleh diunggah.
Repo lokal: branch main, commit terakhir ce90c36, workflow Pages sudah ada di
.github/workflows/pages.yml dan mengunggah public/ saja.

LANGKAH 0 - DIAGNOSIS, lakukan dulu dan laporkan hasilnya sebelum mengubah apa pun:
1. pwd dan ls public/index.html - pastikan folder proyek benar dan terbuka di workspace.
2. git log -1 --oneline dan git status --short.
3. git remote -v.
4. gh auth status (atau cek credential.helper bila gh tidak ada) - pastikan
   akun aktif adalah USERNAME, bukan akun lain.
Kalau folder proyek tidak ada, atau akun aktif bukan USERNAME, BERHENTI.
Jelaskan cek mana yang gagal dan cara memperbaikinya. Jangan membuat repo
di akun yang salah.

LANGKAH 1 - hanya jika diagnosis lolos:
1. Buat repo kosong public bernama CAT_CPNS di akun USERNAME (tanpa README,
   tanpa .gitignore, tanpa license), mis.
   gh repo create USERNAME/CAT_CPNS --public --source . --remote origin
   (atau gh repo create USERNAME/CAT_CPNS --public, lalu set remote).
2. Pastikan origin menunjuk ke repo baru itu.
3. git add -A && git commit (pesan jelas) hanya jika ada perubahan tertunda,
   lalu git push -u origin main.
4. Aktifkan Pages dengan source GitHub Actions:
   gh api -X POST repos/USERNAME/CAT_CPNS/pages -f build_type=workflow
   (kalau gagal, minta pengguna klik Settings > Pages > Source: GitHub Actions).
5. Tunggu workflow "Deploy ke GitHub Pages" selesai:
   gh run list --limit 3 dan gh run watch. Kalau merah, baca log dan perbaiki.
6. Laporkan: URL situs (https://USERNAME.github.io/CAT_CPNS/), status
   workflow, dan hasil cek bahwa /index.html, /ambang_batas.json, dan satu
   gambar paket (mis. /baru/paket_2/img/121_01_soal.png) balas 200.

Larangan: jangan unggah mentah/ atau tools/, jangan ubah isi public/,
jangan pakai akun GitHub lain selain USERNAME, jangan force push.
```

---

## 2. Langkah manual (tanpa Copilot)

1. Buka `https://github.com/new`. Nama `CAT_CPNS`, **Public**, jangan centang
   README. Klik **Create repository**.
2. Buat token: **Settings → Developer settings → Personal access tokens →
   Tokens (classic) → Generate new token**, centang `repo` dan `workflow`.
3. Di terminal proyek:

   ```bash
   cd /mnt/sdcard/web/CAT-CPNS
   git remote set-url origin https://github.com/USERNAME/CAT_CPNS.git
   git push -u origin main
   ```

   Username = akun baru, password = token.
4. Repo → **Settings → Pages → Build and deployment → Source: GitHub Actions**.
5. Tunggu tab **Actions** hijau. Situs: `https://USERNAME.github.io/CAT_CPNS/`.

---

## 3. Catatan

- Semua path di aplikasi relatif, jadi situs tetap jalan di subfolder
  `https://USERNAME.github.io/CAT_CPNS/`.
- `ambang_batas.json` wajib ikut di `public/` (sudah ada).
- `.gitignore` sudah mengabaikan `mentah/`, `*.zip`, dan cache.
- Repo lokal siap: commit `ce90c36`, 193 file `public/`.
- Remote masih akun lama `user-zerone`. Mesin ini menyimpan kredensial
  `mbf-proyek` yang ditolak 403, jadi login akun baru wajib sebelum push.
- Copilot butuh: folder proyek terbuka di workspace + terminal (Agent mode) +
  akun GitHub yang benar. Tanpa ketiganya deploy akan gagal lagi.
