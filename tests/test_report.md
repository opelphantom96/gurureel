# GuruReel — Laporan Uji

**Tanggal:** 25 Nov 2026
**Builder:** subagent Fase 2b-pivot (Muse)
**Proyek:** GuruReel (pivot dari PanenAI, lihat `../build-report.md`)

---

## 1. Set uji

**5 halaman buku** (konten ditulis sendiri oleh builder — BUKAN salinan buku
berhak cipta; lisensi bebas, tidak ada masalah hak cipta):

| # | Halaman | Mapel | Fakta ground truth |
|---|---|---|---|
| 1 | Fotosintesis | IPA | 8 |
| 2 | Sistem Pencernaan Manusia | IPA | 8 |
| 3 | Pecahan Senilai | Matematika | 8 |
| 4 | Gaya dan Gerak | Fisika | 8 |
| 5 | Siklus Air | IPA | 8 |
| **Total** | | | **40 fakta** |

File: `tests/pages/*.png` (render HTML → screenshot Playwright, 988×1300),
ground truth: `tests/pages/manifest.json`.
Hasil mentah: `tests/results/extract-*.json`, `tests/results/lesson-*.json`.

---

## 2. Ekstraksi materi (vision) — 38/40 = 95,0%

Model: `gpt-5-mini`, detail high, `max_completion_tokens=4096`, 1 percobaan
per halaman setelah perbaikan anggaran token (lihat §5). Penilaian: setiap
fakta ground truth dicocokkan manual terhadap `poin_penting` + `istilah` +
`rumus_atau_contoh` hasil ekstraksi.

| Halaman | Fakta tertangkap | Yang terlewat |
|---|---|---|
| Fotosintesis | 8/8 | — |
| Pencernaan | 8/8 | — (pankreas + empedu hati tergabung dalam 1 butir, tetap terhitung) |
| Pecahan | 7/8 | "Jika pembilang dan penyebut dikali bilangan berbeda, nilai pecahan berubah" |
| Gaya dan Gerak | 8/8 | — |
| Siklus Air | 7/8 | "Siklus air menjaga ketersediaan air bersih di bumi" |
| **Total** | **38/40 = 95,0%** | |

**Halusinasi: 0.** Semua poin yang diekstrak setia pada isi halaman; tidak
ada fakta yang dikarang. Judul + mapel benar 5/5. Rumus fotosintesis
`6CO2 + 6H2O + cahaya → C6H12O6 + 6O2` dan `1/2 = 2/4 = 3/6` terekstrak benar.

**Catatan variansi antar-run:** saat demo-drive live (alur aplikasi penuh),
ekstraksi Pecahan MENANGKAP fakta peringatan "bilangan berbeda" yang terlewat
di run uji. Angka 95% adalah hasil run uji yang tercatat di atas; run lain
bisa sedikit berbeda (±1 fakta). Tidak ada run yang mengarang fakta.

---

## 3. Naskah + kuis (model teks) — 23/25 = 92% soal benar

Model: `gpt-4o-mini`, temperature 0. Per pelajaran: 3 adegan + 5 soal pilihan
ganda. Penilaian: setiap soal diperiksa manual terhadap materi halaman
(ground truth): apakah jawaban yang ditandai benar, dan apakah TIDAK ADA
pilihan lain yang juga benar.

| Pelajaran | Soal benar | Soal cacat |
|---|---|---|
| Fotosintesis | 5/5 | — |
| Pencernaan | 5/5 | — |
| Pecahan | 4/5 | **Q3**: "Contoh pecahan senilai mana yang benar?" — 1/2=2/4 (ditandai benar) DAN 1/5=2/10 (pilihan 3) sama-sama benar. |
| Gaya dan Gerak | 5/5 | — |
| Siklus Air | 4/5 | **Q4**: "Apa peran tumbuhan dalam siklus air?" — jawaban "Menghasilkan uap air" tidak tepat (seharusnya "melepas air lewat daun / transpirasi"), dan pengecoh "Menyerap air tanah" juga benar sebagian (akar memang menyerap air). |
| **Total** | **23/25 = 92%** | **2 soal ambigu** |

**Validator otomatis** (`lesson.py::validate`, cek jawaban benar berdasar
materi) menangkap **1 dari 2** soal cacat (Siklus Air Q4 ditandai
`_validation_problems`, dan UI menampilkannya sebagai peringatan). Pecahan Q3
lolos karena jawaban yang ditandai memang berdasar materi — validator tidak
memeriksa apakah pengecoh juga benar. Ini keterbatasan yang dicatat jujur di
README dan UI.

**Kualitas naskah (spot-check):** narasi 3 adegan setia pada materi di semua
pelajaran. Cacat kecil non-fatal: diagram adegan 2 Fotosintesis berurutan
`Cahaya → Klorofil → Kloroplas` (urutan agak janggal); kolom `formula` kadang
diisi kalimat biasa ("Satuan gaya adalah newton…", Gaya dan Gerak adegan 3).

**Keandalan generasi:** 5/5 berhasil; Pecahan butuh 2 percobaan (percobaan
pertama gagal parse JSON, retry otomatis berhasil).

---

## 4. Render video — berhasil penuh (2 video)

| Video | Durasi | Resolusi | Hasil |
|---|---|---|---|
| Fotosintesis (via `render.py`, uji pipeline) | 61,2 dtk | 1280×720 H.264+AAC | ✅ Penuh, audio 61,19 dtk sinkron (tidak terpotong), frame diperiksa visual |
| Pecahan Senilai (via aplikasi, demo-drive) | 65,2 dtk | 1280×720 H.264+AAC | ✅ Penuh, terdaftar di perpustakaan aplikasi |

Pemeriksaan visual frame: judul + 3 adegan + outro tampil benar; satu bug
layout ditemukan dan DIPERBAIKI (teks istilah menabrak footer pada adegan
padat → auto-fit zoom, terverifikasi di frame ulang). Durasi adegan
diturunkan dari durasi narasi gTTS asli, jadi tidak ada narasi yang terpotong.

---

## 5. Alur aplikasi end-to-end (demo-drive Playwright) — berhasil penuh

Driver: `tests/demo-drive.js`, contoh Pecahan Senilai, server di 127.0.0.1:8124.

| Langkah | Hasil |
|---|---|
| Buka home, 5 contoh tampil | ✅ |
| Pilih contoh → preview foto | ✅ |
| Ekstrak (vision nyata) | ✅ materi tampil lengkap |
| Susun pelajaran + kuis (model teks nyata) | ✅ 3 adegan + 5 soal |
| Render video (job background + polling) | ✅ video 65,2 dtk, player tampil |
| Kuis interaktif (5 soal, klik jawaban) | ✅ skor tampil (2/5 — driver mengklik buta pilihan ke-2; penskoran bekerja) |
| Perpustakaan pelajaran | ✅ 2 pelajaran terdaftar |

Screenshot: `demo/screenshots/01-home.png` … `07-quiz-score.png`.

---

## 6. Yang mentok / gagal selama build (dicatat, bukan disembunyikan)

1. **gpt-5-mini mengembalikan teks kosong** (4× beruntun, lalu 3×3 retry
   gagal) pada `max_completion_tokens=2048`. Akar masalah: token reasoning
   model memakan seluruh anggaran sehingga 0 token tersisa untuk output.
   Perbaikan: default 4096 + retry + fallback `gpt-4o-mini`. Setelah itu
   5/5 ekstraksi berhasil dalam 1 percobaan.
2. **Bug path relatif di `render.py`**: node dijalankan dengan `cwd=workdir`
   tapi diberi path relatif → ENOENT. Diperbaiki ke path absolut.
3. **Bug routing `/static/` di `server.py`**: handler menyajikan dari folder
   STATIC sehingga `/static/app.js` 404. Diperbaiki (strip prefix).
4. **pkill menembak shell sendiri** saat restart server (pola cocok dengan
   command sendiri). Diatasi dengan kill berbasis PID / tanpa pkill.
5. **Teks istilah menabrak footer** pada adegan padat (frame 450
   Fotosintesis). Diperbaiki dengan auto-fit zoom di `scene.html`.
6. **Narasi lebih panjang dari video** pada uji pipeline awal (43,4 dtk audio
   vs 41,1 dtk video). Diperbaiki: durasi adegan diturunkan dari durasi
   audio (`render.py`).

## 7. Biaya terukur

- Ekstraksi 1 halaman: ~3.600–5.000 token (`gpt-5-mini`) ≈ $0,002–0,004.
- Pelajaran + kuis 1 materi: ~2.000–3.000 token (`gpt-4o-mini`) ≈ $0,001.
- Seluruh fase build ini: < $0,50 dari kredit Qodo yang sudah ada.
