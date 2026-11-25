# GuruReel — Foto Halaman Buku → Video Pelajaran Animasi + Kuis

**SLAY HACKS 2026** (Devpost) — prototipe fungsional. Foto satu halaman buku paket
→ AI membaca materinya → menyusun naskah pelajaran 3 adegan → merender video
pelajaran animasi berbahasa Indonesia (narasi suara) → kuis pilihan ganda dari
materi yang sama.

> Pivot dari PanenAI (lihat `../build-report.md`): diagnosis vision PanenAI
> mentok di akurasi 33,3% (ambang checkpoint 60%). GuruReel memakai vision
> untuk tugas yang memang bisa dilakukan model umum dengan baik — membaca teks
> halaman buku — dan diukur terbuka: **ekstraksi 95,0% (38/40 fakta)** pada
> 5 halaman uji, kuis **92% (23/25 soal benar)**.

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
| `extract.py` | Foto → materi terstruktur (judul, ringkasan, poin penting, istilah, rumus) via vision `gpt-5-mini` detail high, `max_completion_tokens=4096`, retry 3× + fallback `gpt-4o-mini`. Hanya memakai isi foto — tidak menambah fakta dari luar. |
| `lesson.py` | Materi → naskah 3 adegan + kuis 5 soal via `gpt-4o-mini` (temperature 0, JSON). Validator menolak soal yang jawaban benarnya tidak berdasar materi. |
| `render.py` + `render/` | Naskah → MP4 1280×720 (H.264+AAC): narasi per adegan via gTTS → durasi adegan diturunkan dari durasi audio asli (narasi tidak terpotong) → frame animasi deterministik `renderAt(t)` di-capture Playwright 10 fps → audio ditempel per adegan (adelay) → ffmpeg mux. |
| `static/` | Frontend mobile-first (HTML/CSS/JS tanpa build step, tanpa CDN): upload/contoh → materi → naskah → render → video + kuis interaktif. |
| `tests/` | Set uji 5 halaman buku (konten ditulis sendiri, bebas lisensi) + `demo-drive.js` (alur penuh via Playwright). |

## Hasil uji (ringkas — detail di `tests/test_report.md`)

| Pengujian | Hasil |
|---|---|
| Ekstraksi materi, 5 halaman × 8 fakta | **38/40 = 95,0%** recall fakta; 0 halusinasi (semua poin setia pada halaman). 2 fakta terlewat: peringatan "bilangan berbeda" (pecahan) + "menjaga air bersih" (siklus air). |
| Kuis, 5 pelajaran × 5 soal | **23/25 = 92%** soal benar dan tidak ambigu. 2 soal cacat: Pecahan Q3 (dua jawaban benar: 1/2=2/4 dan 1/5=2/10) dan Siklus Air Q4 (jawaban "menghasilkan uap air" tidak tepat + pengecoh "menyerap air tanah" juga benar sebagian). Validator otomatis menangkap 1 dari 2. |
| Render video, 1 pelajaran penuh | **Berhasil penuh**: Fotosintesis 61,2 dtk, 1280×720, H.264+AAC, audio 61,19 dtk (sinkron, tidak terpotong), frame diperiksa visual — bersih, tanpa tumpang tindih teks setelah auto-fit. |
| Alur aplikasi end-to-end (demo-drive) | Lihat `tests/test_report.md` + `demo/screenshots/`. |

## Keterbatasan jujur

1. **Ekstraksi butuh foto yang jelas.** Teks kecil/buram/miring menurunkan hasil; aplikasi tidak mengarang bila tidak terbaca — tapi juga tidak bisa memperbaiki foto buruk.
2. **Kuis kadang punya soal ambigu** (2 dari 25 dalam uji). Validator menangkap sebagian; soal yang ditandai harus ditinjau guru sebelum dipakai di kelas.
3. **Video adalah animasi adegan** (teks + diagram + rumus), bukan rekaman manusia dan bukan animasi karakter. Gerakannya sederhana: fade/slide + diagram alur.
4. **Render lambat** (±1–2 menit per video, mayoritas capture frame + TTS). Demo memakai video yang sudah di-render; antrean render hanya satu pekerjaan dalam satu waktu per proses.
5. **Bergantung pada API berbayar (kredit hibah).** Vision + teks memakai konektor `custom.openai` (model mini saja, dari kredit US$50 Qodo, kedaluwarsa 3 Jan 2027). gTTS gratis tanpa kunci. Bila kredit habis, ekstraksi/pelajaran gagal dengan pesan jujur (tidak ada hasil palsu).
6. **gpt-5-mini kadang mengembalikan teks kosong** bila anggaran token terlalu kecil — sudah dimitigasi (`max_completion_tokens=4096`, retry, fallback `gpt-4o-mini`).

## Biaya pemakaian (terukur 25 Nov 2026)

- Ekstraksi 1 halaman: ~3.600–5.000 token total (~$0,002–0,004).
- Pelajaran + kuis 1 materi: ~2.000–3.000 token gpt-4o-mini (~$0,001).
- Seluruh fase build ini: estimasi < $0,50 dari kredit yang sudah ada.

## File-file utama

- `server.py`, `extract.py`, `lesson.py`, `render.py`, `render/scene.html`, `render/render-frames.js`
- `static/index.html`, `static/app.js`, `static/styles.css`, `static/samples/` (5 halaman contoh)
- `lessons/20261125-fotosintesis/video.mp4` — video contoh siap tonton
- `tests/test_report.md` — laporan uji lengkap
- `demo/screenshots/` — screenshot alur demo nyata
- `demo-video.mp4` (di folder proyek) — video demo 2–4 menit untuk submission
