# GuruReel — Foto Halaman Buku → Video Pelajaran Animasi + Kuis

**SLAY HACKS 2026** (Devpost) — prototipe fungsional. Foto satu halaman buku paket
→ AI membaca materinya → menyusun naskah pelajaran 3 adegan → merender video
pelajaran animasi berbahasa Indonesia (narasi suara) → kuis pilihan ganda dari
materi yang sama.

> Pivot dari PanenAI (lihat `../build-report.md`): diagnosis vision PanenAI
> mentok di akurasi 33,3% (ambang checkpoint 60%). GuruReel memakai vision
> untuk tugas yang memang bisa dilakukan model umum dengan baik — membaca teks
> halaman buku — dan diukur terbuka: **ekstraksi 95,0% (38/40 fakta)** pada
> 5 halaman uji (25 Nov 2026, `gpt-5-mini`), kuis **92% (23/25 soal benar)**.
> Uji ulang 23 Des 2026 (validator kuis diperkuat, lihat
> `tests/test_report.md` §8): validator baru menangkap **2/2 soal cacat lama**
> (false positive 2/23), kuis segar **24/25 = 96%**; tetapi `gpt-5-mini`
> sudah deprecated sehingga ekstraksi fallback `gpt-4o-mini` turun ke
> **31/40 = 77,5%** — dicatat apa adanya di bawah.

## Cara menjalankan demo

```bash
cd gurureel
python3 server.py --port 8000
# buka http://127.0.0.1:8000/
```

Alur demo: pilih salah satu dari 5 halaman contoh (atau foto halaman bukumu
sendiri) → **Ekstrak materi dengan AI** → **Susun pelajaran & kuis** →
**Render video pelajaran** (±1–2 menit) → tonton video + kerjakan kuis.
Satu pelajaran contoh (Fotosintesis, video 61 detik) sudah jadi dan ada di
perpustakaan bawah halaman.

## Arsitektur

| Modul | Fungsi |
|---|---|
| `server.py` | Server demo, Python stdlib saja (tanpa dependensi). Endpoint: `/api/extract`, `/api/lesson`, `/api/render` (job background + polling), `/api/samples`, `/api/lessons`. |
| `extract.py` | Foto → materi terstruktur (judul, ringkasan, poin penting, istilah, rumus) via vision `gpt-4o-mini` detail high (default diganti 23 Des 2026: `gpt-5-mini` deprecated, error `model_not_found`), retry 3× + fallback. Hanya memakai isi foto — tidak menambah fakta dari luar. |
| `lesson.py` | Materi → naskah 3 adegan + kuis 5 soal via `gpt-4o-mini` (temperature 0, JSON). Validator 3 lapis menolak soal ambigu — soal valid hanya bila tepat satu pilihan benar menurut materi dan itu yang ditandai: (1) aritmetika deterministik eksak (`Fraction`) untuk kesetaraan pecahan/angka, (2) adjudikator `gpt-4o-mini` temperature 0 menilai tiap pilihan BENAR/SALAH tanpa tahu jawaban ditandai (gagal = ditandai "tidak terverifikasi"), (3) grounding kata kunci jawaban di materi. Soal ditandai diperbaiki per-soal maks 2 putaran terbatas, hasil masalah paling sedikit yang dipakai (`_validation_problems` + `_validation_history`). |
| `render.py` + `render/` | Naskah → MP4 1280×720 (H.264+AAC): narasi per adegan via gTTS → durasi adegan diturunkan dari durasi audio asli (narasi tidak terpotong) → frame animasi deterministik `renderAt(t)` di-capture Playwright 10 fps → audio ditempel per adegan (adelay) → ffmpeg mux. |
| `static/` | Frontend mobile-first (HTML/CSS/JS tanpa build step, tanpa CDN): upload/contoh → materi → naskah → render → video + kuis interaktif. |
| `tests/` | Set uji 5 halaman buku (konten ditulis sendiri, bebas lisensi) + `demo-drive.js` (alur penuh via Playwright). |

## Hasil uji (ringkas — detail di `tests/test_report.md`)

| Pengujian | Hasil |
|---|---|
| Ekstraksi materi, 5 halaman × 8 fakta | **38/40 = 95,0%** recall fakta; 0 halusinasi (semua poin setia pada halaman). 2 fakta terlewat: peringatan "bilangan berbeda" (pecahan) + "menjaga air bersih" (siklus air). |
| Kuis, 5 pelajaran × 5 soal | **23/25 = 92%** soal benar dan tidak ambigu. 2 soal cacat: Pecahan Q3 (dua jawaban benar: 1/2=2/4 dan 1/5=2/10) dan Siklus Air Q4 (jawaban "menghasilkan uap air" tidak tepat + pengecoh "menyerap air tanah" juga benar sebagian). Validator lama menangkap 1 dari 2. |
| **Uji ulang 23 Des 2026: validator baru pada 25 soal lama** | Menangkap **2/2 soal cacat** (Pecahan Q3 via aritmetika+adjudikator; Siklus Air Q4 via grounding), **false positive 2/23** soal baik (Pecahan Q2, Siklus Air Q2 — keduanya oleh adjudikator). Hasil mentah `tests/results/validator-v2-old25.json`. |
| **Uji ulang 23 Des 2026: ekstraksi segar** | **31/40 = 77,5%** (turun dari 38/40), 0 halusinasi poin, judul benar 4/5 (Fotosintesis terbaca "Fotografi"). Penyebab terukur: `gpt-5-mini` deprecated, kelima halaman dijawab fallback `gpt-4o-mini` yang poinnya berhenti di tengah halaman. |
| **Uji ulang 23 Des 2026: kuis segar** | **24/25 = 96%** soal benar manual dari materi ekstraksi segar; 1 soal cacat lolos validator (Fotosintesis Q5: dua pilihan sama-sama potongan rumus). Dua pelajaran sempat ditandai validator lalu bersih setelah 1 putaran perbaikan per-soal. |
| Render video, 1 pelajaran penuh | **Berhasil penuh**: Fotosintesis 61,2 dtk, 1280×720, H.264+AAC, audio 61,19 dtk (sinkron, tidak terpotong), frame diperiksa visual — bersih, tanpa tumpang tindih teks setelah auto-fit. |
| Alur aplikasi end-to-end (demo-drive) | Lihat `tests/test_report.md` + `demo/screenshots/`. |

## Keterbatasan jujur

1. **Ekstraksi butuh foto yang jelas.** Teks kecil/buram/miring menurunkan hasil; aplikasi tidak mengarang bila tidak terbaca — tapi juga tidak bisa memperbaiki foto buruk.
2. **Kuis kadang punya soal ambigu** (2 dari 25 uji lama; 1 dari 25 kuis segar 23 Des 2026 lolos validator). Validator baru menangkap 2/2 cacat lama tetapi juga menandai 2/23 soal baik (false positive adjudikator, dan adjudikator temperature 0 tidak sepenuhnya deterministik antar-run); soal yang ditandai — dan idealnya semua soal — harus ditinjau guru sebelum dipakai di kelas.
3. **Video adalah animasi adegan** (teks + diagram + rumus), bukan rekaman manusia dan bukan animasi karakter. Gerakannya sederhana: fade/slide + diagram alur.
4. **Render lambat** (±1–2 menit per video, mayoritas capture frame + TTS). Demo memakai video yang sudah di-render; antrean render hanya satu pekerjaan dalam satu waktu per proses.
5. **Bergantung pada API berbayar (kredit hibah).** Vision + teks memakai konektor `custom.openai` (model mini saja, dari kredit US$50 Qodo, kedaluwarsa 3 Jan 2027). gTTS gratis tanpa kunci. Bila kredit habis, ekstraksi/pelajaran gagal dengan pesan jujur (tidak ada hasil palsu).
6. **Model vision utama bisa deprecated sewaktu-waktu.** `gpt-5-mini` (ekstraksi 95% pada 25 Nov 2026) sudah deprecated per 23 Des 2026; fallback `gpt-4o-mini` terukur lebih lemah (31/40, 1 judul salah). Angka 95% adalah hasil model yang sudah tidak tersedia, bukan jaminan hasil hari ini.

## Biaya pemakaian (terukur)

- 25 Nov 2026: ekstraksi 1 halaman ~3.600–5.000 token total (~$0,002–0,004,
  `gpt-5-mini`); pelajaran + kuis ~2.000–3.000 token (~$0,001).
- Uji ulang 23 Des 2026: ekstraksi fallback `gpt-4o-mini` detail high
  26.435–26.564 token/halaman (prompt gambar saja 25.880 token);
  pelajaran + kuis + adjudikator 3.790–3.986 token per pelajaran bersih,
  6.327–6.605 token bila 1 putaran perbaikan per-soal terpicu; adjudikator
  25 soal lama 7.942 token total. Semua dari kredit hibah yang sudah ada.

## File-file utama

- `server.py`, `extract.py`, `lesson.py`, `render.py`, `render/scene.html`, `render/render-frames.js`
- `static/index.html`, `static/app.js`, `static/styles.css`, `static/samples/` (5 halaman contoh)
- `lessons/20261125-fotosintesis/video.mp4` — video contoh siap tonton
- `tests/test_report.md` — laporan uji lengkap
- `demo/screenshots/` — screenshot alur demo nyata
- `demo-video.mp4` (di folder proyek) — video demo 2–4 menit untuk submission
