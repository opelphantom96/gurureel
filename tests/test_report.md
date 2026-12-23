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

---

## 8. Uji ulang 23 Des 2026 — validator kuis diperkuat

**Tanggal:** 23 Des 2026 (penguatan disetujui user; deadline edit SLAY HACKS
26 Des 2026 05:00 WIB). Laporan lama di atas tidak diubah; bagian ini
menambah hasil uji ulang dengan metode dan angka persis.

### 8.1 Perubahan validator (`lesson.py`)

Soal kini valid hanya bila **tepat satu pilihan benar menurut materi dan
pilihan itu yang ditandai `jawaban_benar`**. Tiga lapis:

1. **Aritmetika deterministik** (`fractions.Fraction`, eksak): kesetaraan
   di dalam pilihan (`1/2 = 2/4`, `1/5 = 2/10`, rantai `=`, "senilai
   dengan", desimal koma, operator kata ditambah/dikurang/dikali/dibagi),
   soal "senilai dari/dengan a/b" dengan pilihan pecahan polos, dan soal
   "hasil dari …" beroperator eksplisit. >1 pilihan bernilai benar, atau
   jawaban ditandai bernilai salah, langsung ditandai tanpa model.
2. **Adjudikator model** (`gpt-4o-mini`, temperature 0, helper yang sama):
   menilai tiap pilihan BENAR/SALAH hanya berdasarkan materi, **tanpa**
   diberi tahu jawaban yang ditandai. Ditandai bila jumlah BENAR ≠ 1 atau
   yang BENAR bukan `jawaban_benar`. Bila adjudikator gagal/output tidak
   bisa dipakai, soal ditandai "tidak terverifikasi" — tidak diam-diam lolos.
3. **Grounding lama**: kata kunci jawaban ditandai harus muncul di materi.

`make_lesson` (signature kompatibel dengan `server.py`, yang hanya memanggil
`make_lesson(material)`): bila ada soal ditandai, maks **2 putaran perbaikan
terbatas** — perbaikan per-soal yang ditandai lebih dulu, regenerasi
pelajaran utuh dengan umpan balik masalah bila perbaikan per-soal tidak
mungkin — lalu memilih hasil dengan masalah paling sedikit. Riwayat lengkap
di `_validation_history`, masalah akhir di `_validation_problems`.
Prompt generasi juga diperketat (pengecoh tidak boleh benar sebagian/setara
aritmetika; jangan pasangkan mengalikan vs membagi dengan bilangan sama).

Temuan sampingan yang memaksa perubahan `extract.py`: **`gpt-5-mini` sudah
deprecated** (diamati 23 Des 2026, error `model_not_found` di setiap
panggilan; ekstraksi segar di bawah jatuh ke fallback `gpt-4o-mini` setelah
3 retry sia-sia per halaman). Default `extract.py` kini `gpt-4o-mini` agar
tidak membuang retry; fallback lama tetap ada untuk model lain.

### 8.2 Validator baru pada 25 soal lama — tertangkap 2/2, false positive 2/23

Metode: `python3 tests/run_validator_v2_old25.py` menjalankan
`validate_detailed` pada `tests/results/lesson-*.json` lama dengan materi
pasangannya `extract-*.json`. Ground truth cacat dari §3: Pecahan Q3 dan
Siklus Air Q4; 23 soal lain baik. Hasil mentah:
`tests/results/validator-v2-old25.json`.

| Soal cacat lama | Tertangkap? | Lapis yang menangkap |
|---|---|---|
| Pecahan Q3 (1/2=2/4 dan 1/5=2/10) | ✅ | aritmetika deterministik + adjudikator |
| Siklus Air Q4 ("Menghasilkan uap air") | ✅ | grounding (adjudikator justru menilai jawaban ditandai BENAR — "menghasilkan uap air melalui transpirasi" — dan tidak menandai soal ini) |

**False positive: 2 dari 23 soal baik** pada run final yang tersimpan:
Pecahan Q2 (adjudikator menilai "Membagi pecahan" juga BENAR) dan Siklus Air
Q2 (adjudikator menilai "Menjadi awan" juga BENAR untuk "apa yang terjadi
saat air menguap", padahal itu tahap berikutnya). Catatan variansi: validator
dijalankan 3× selama pengembangan (prompt adjudikator ditambah satu aturan
umum "hasil langsung tahap yang ditanyakan" setelah run pertama);
false positive berturut-turut 1/23, 2/23, 2/23 dan soal cacat tertangkap
2/2 di ketiga run. Adjudikator temperature 0 pun tidak sepenuhnya
deterministik antar-run. Biaya adjudikator run final: 7.942 token total
untuk 25 soal (5 panggilan, satu per pelajaran).

Validator lama menangkap 1/2; validator baru menangkap **2/2** dengan harga
**2/23 false positive** (soal baik ikut ditandai → memicu perbaikan/regenerasi
yang sebenarnya tidak perlu, bukan soal cacat yang lolos).

### 8.3 Ekstraksi segar — 31/40 = 77,5% (turun dari 38/40), 0 halusinasi poin, judul 4/5

Metode persis sama dengan §2: `python3 extract.py --image tests/pages/<id>.png`
untuk 5 halaman, tiap fakta `manifest.json` dicocokkan manual terhadap
`poin_penting` + `istilah` + `rumus_atau_contoh` (bukan `teks_terbaca`).
Hasil mentah: `tests/results/extract-v2-*.json`. Bedanya: model yang
benar-benar menjawab adalah fallback **`gpt-4o-mini`** di kelima halaman,
karena `gpt-5-mini` deprecated (lihat §8.1) — jadi angka ini mengukur
ekstraksi model fallback, bukan model uji lama.

| Halaman | Fakta tertangkap | Yang terlewat (di poin/istilah/rumus) |
|---|---|---|
| Fotosintesis | 7/8 | "Klorofil memberi warna hijau pada daun" (ada di `teks_terbaca`, tidak di poin). **Judul salah: "Fotografi"** |
| Pencernaan | 5/8 | penyerapan di usus halus; pankreas menghasilkan enzim; hati menghasilkan empedu (ketiganya ada di `teks_terbaca`) |
| Pecahan | 5/8 | 1/3 dikali 2/2 menjadi 2/6; dipakai menyamakan penyebut; peringatan bilangan berbeda (ada di `teks_terbaca`) |
| Gaya dan Gerak | 7/8 | rem sepeda karena gesekan menekan roda (ada di `teks_terbaca`) |
| Siklus Air | 7/8 | menjaga ketersediaan air bersih (ada di `teks_terbaca`) |
| **Total** | **31/40 = 77,5%** | |

**Halusinasi poin: 0** — semua poin setia pada halaman. Kesalahan faktual:
1 judul halaman salah ("Fotografi" untuk Fotosintesis; judul benar 4/5,
mapel benar 5/5). Istilah "pembilang/penyebut" diberi arti tersirat yang
benar tapi tidak tertulis eksplisit di halaman. Pola kegagalan fallback:
`teks_terbaca` hampir lengkap, tetapi `poin_penting` berhenti di tengah
halaman sehingga fakta paruh akhir hilang dari poin. Angka ekstraksi
**tidak membaik — turun 38/40 → 31/40** karena model utama deprecated;
ini dicatat apa adanya, bukan ditutupi angka lama.

### 8.4 Kuis segar — 24/25 = 96% (dari 23/25), 1 soal cacat lolos validator

Metode: `python3 lesson.py --material tests/results/extract-v2-<id>.json`
untuk 5 materi ekstraksi segar (sistem final: validator 3 lapis + perbaikan
per-soal maks 2 putaran). Tiap soal diperiksa manual terhadap materi
ekstraksi segar pasangannya: jawaban ditandai benar? ada pilihan lain yang
juga benar? Hasil mentah: `tests/results/lesson-v2-*.json`.

| Pelajaran | Soal benar | Catatan |
|---|---|---|
| Fotosintesis | 4/5 | **Q5 cacat**: "Apa rumus fotosintesis?" — jawaban ditandai "6CO2 + 6H2O + cahaya" (sisi kiri saja) dan pengecoh "C6H12O6 + 6O2" (sisi kanan saja); keduanya potongan rumus yang sama, tidak ada pilihan rumus lengkap. Validator tidak menandainya (`_validation_problems: []`). |
| Pencernaan | 5/5 | Q5 penyerapan usus halus berdasar `teks_terbaca` materi (fakta itu terlewat di poin ekstraksi, lihat §8.3). |
| Pecahan | 5/5 | Generasi awal ditandai validator di Q5, diperbaiki per-soal 1 putaran → bersih. |
| Gaya dan Gerak | 5/5 | Generasi awal ditandai validator di Q4 (dua pilihan dinilai BENAR), diperbaiki per-soal 1 putaran → bersih. |
| Siklus Air | 5/5 | Bersih sejak generasi awal. |
| **Total** | **24/25 = 96%** | 1 soal ambigu lolos validator |

Riwayat pengembangan yang jujur: generasi segar pertama (sebelum lapis
deterministik pola "senilai dari a/b" dan sebelum perbaikan per-soal, hanya
regenerasi utuh maks 2×) menghasilkan Pecahan Q3 ambigu (2/4 dan 4/8 sama-sama
senilai dengan 1/2 — ditandai adjudikator, tetapi regenerasi utuh 2× gagal
memperbaikinya) dan Q5 ambigu manual ("membagi dengan bilangan yang sama"
juga benar; validator melewatkannya), total manual saat itu 23/25. File
antara itu disimpan sebagai `tests/results/lesson-v2-pecahan-intermediate.json`.
Setelah dua penguatan di atas, generasi ulang final dari materi yang sama
menghasilkan 24/25 di atas. Perbandingan 23/25 → 24/25 adalah antar-run
dengan materi ekstraksi yang juga berbeda (§8.3), bukan A/B terkontrol;
klaim yang aman: validator baru menangkap kedua cacat lama (2/2) dan pada
kuis segar final hanya 1 dari 25 soal cacat manual, yang tetap lolos
validator — guru tetap harus meninjau soal bertanda maupun tidak.

Biaya terukur uji ulang: ekstraksi fallback ±26.435–26.564 token/halaman
(prompt gambar detail-high `gpt-4o-mini` 25.880 token — jauh lebih besar
dari ekstraksi `gpt-5-mini` lama); pelajaran+kuis+adjudikator 3.790–3.986
token per pelajaran bersih, 6.327–6.605 token bila 1 putaran perbaikan
per-soal terpicu.
