#!/usr/bin/env python3
"""Build the GuruReel demo video (2-4 min, 1280x720, MP4).

Visuals: REAL screenshots of the real app from tests/demo-drive.js
(no mockups) + a REAL 20s clip of a lesson video the app itself rendered
(Fotosintesis) + PIL title/closing cards.
Audio: Indonesian narration via gTTS (free, no key); the lesson clip keeps
its own narration audio.
Subtitles: English SRT burned in with libass.
Output: demo-video.mp4 (project root).
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
SHOTS = os.path.join(BASE, "demo", "screenshots")
WORK = os.path.join(BASE, "demo", "video-work")
OUT = os.path.join(BASE, "demo-video.mp4")
LESSON_CLIP_SRC = os.path.join(BASE, "lessons", "20261125-fotosintesis", "video.mp4")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# (image, narration_id, subtitle_en) — image None means lesson clip
SEGMENTS = [
    ("title.png",
     "GuruReel. Foto halaman buku, jadi video pelajaran.",
     "GuruReel. A photo of a textbook page becomes an animated lesson video."),
    ("01-home.png",
     "Siswa belajar dari buku paket yang padat dan membosankan. Video belajar yang bagus umumnya berbahasa Inggris, atau tidak mengikuti kurikulum Indonesia. GuruReel mengubah foto halaman buku menjadi video pelajaran animasi berbahasa Indonesia, lengkap dengan kuis.",
     "Students learn from dense, boring textbooks. Good lesson videos are usually in English or don't follow the Indonesian curriculum. GuruReel turns a photo of a textbook page into an animated lesson video in Indonesian, complete with a quiz."),
    ("02-sample-chosen.png",
     "Saya coba dengan contoh: halaman Pecahan Senilai. Bisa juga foto halaman buku sendiri dari HP.",
     "Let me try a sample: a page about equivalent fractions. You can also photograph your own textbook page from a phone."),
    ("03-material.png",
     "Dalam hitungan detik, AI membaca halaman itu: judul, ringkasan, poin penting, dan istilah. Hanya dari isi foto, tanpa mengarang fakta dari luar.",
     "Within seconds, the AI reads the page: title, summary, key points, and terms. Only from what's on the photo - it never invents facts."),
    ("04-lesson.png",
     "Lalu AI menyusun naskah tiga adegan dan lima soal kuis dari materi yang sama.",
     "Then the AI writes a three-scene lesson script and five quiz questions from the same material."),
    (None,  # lesson clip, native audio
     None,
     "[Clip of a lesson video rendered by GuruReel itself - narration in Indonesian]"),
    ("05-video.png",
     "Video pelajaran selesai di-render: enam puluh lima detik, dengan narasi suara, siap ditonton dan diunduh.",
     "The lesson video finishes rendering: 65 seconds, with voice narration, ready to watch and download."),
    ("07-quiz-score.png",
     "Terakhir, kuis interaktif: jawab soalnya, langsung tahu benar atau salah, beserta penjelasannya.",
     "Finally, the interactive quiz: answer, and immediately see right or wrong, with an explanation."),
    ("closing.png",
     "Jujur saja: ekstraksi materi kami 95 persen dari 40 fakta pada lima halaman uji. Kuis 92 persen, dua dari dua puluh lima soal masih ambigu dan kami tandai. Setiap langkahnya bekerja, dan angkanya kami ukur terbuka. GuruReel, untuk SLAY HACKS dua ribu dua puluh enam.",
     "Honestly: our extraction scores 95 percent on 40 facts across five test pages. The quiz scores 92 percent - two of 25 questions are still ambiguous, and we flag them. Every step works, and we measured the numbers openly. GuruReel, for SLAY HACKS 2026."),
]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd), "\n", r.stderr[-2000:])
        sys.exit(1)
    return r


def card(path, lines, sub=None):
    img = Image.new("RGB", (1280, 720), (15, 42, 29))
    d = ImageDraw.Draw(img)
    for x in range(720):
        g = int(15 + 12 * x / 720)
        d.line([(0, x), (1280, x)], fill=(g, 42 + int(28 * x / 720), 29 + int(10 * x / 720)))
    f_big = ImageFont.truetype(FONT, 72)
    f_med = ImageFont.truetype(FONT, 32)
    f_small = ImageFont.truetype(FONT_REG, 26)
    y = 250
    for line in lines:
        bb = d.textbbox((0, 0), line, font=f_big)
        d.text(((1280 - (bb[2] - bb[0])) / 2, y), line, font=f_big, fill="white")
        y += 95
    if sub:
        bb = d.textbbox((0, 0), sub, font=f_med)
        d.text(((1280 - (bb[2] - bb[0])) / 2, y + 10), sub, font=f_med, fill="#9ed8b4")
    d.text((40, 670), "GuruReel — SLAY HACKS 2026", font=f_small, fill="#9ed8b4")
    img.save(path)


def probe_dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def tts(text, out):
    from gtts import gTTS
    gTTS(text, lang="id").save(out)


def srt_time(t):
    ms = int(round(t * 1000))
    h, m = divmod(ms // 1000, 3600)
    m, s = divmod(m, 60)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms % 1000)


def main():
    os.makedirs(WORK, exist_ok=True)
    for shot in ("01-home.png", "02-sample-chosen.png", "03-material.png",
                 "04-lesson.png", "05-video.png", "07-quiz-score.png"):
        if not os.path.exists(os.path.join(SHOTS, shot)):
            print("MISSING screenshot:", shot); sys.exit(1)
    if not os.path.exists(LESSON_CLIP_SRC):
        print("MISSING lesson video:", LESSON_CLIP_SRC); sys.exit(1)
    card(os.path.join(WORK, "title.png"), ["🎬 GuruReel"],
         "Foto halaman buku, jadi video pelajaran.")
    card(os.path.join(WORK, "closing.png"), ["GuruReel"],
         "Foto buku → video pelajaran + kuis.")

    # Build clips in order; returns (clip_path, duration)
    clips = []
    for i, (img, id_text, en_text) in enumerate(SEGMENTS):
        if img is None:
            # lesson clip: 20s excerpt (t=6..26) re-encoded to 30fps
            part = os.path.join(WORK, "clip%02d.mp4" % i)
            run(["ffmpeg", "-y", "-v", "error", "-ss", "6", "-i", LESSON_CLIP_SRC,
                 "-t", "20", "-vf", "fps=30,format=yuv420p",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                 "-c:a", "aac", "-b:a", "128k", part])
            dur = probe_dur(part)
            clips.append((part, dur, en_text))
            print("clip %d (lesson) dur %.1fs" % (i, dur))
            continue
        audio = os.path.join(WORK, "seg%02d.mp3" % i)
        if not os.path.exists(audio) or os.path.getsize(audio) < 1000:
            print("TTS seg", i)
            tts(id_text, audio)
        dur = probe_dur(audio) + 1.6
        if i in (0, len(SEGMENTS) - 1):
            dur += 2.0
        src = os.path.join(WORK, img) if img in ("title.png", "closing.png") \
            else os.path.join(SHOTS, img)
        part = os.path.join(WORK, "clip%02d.mp4" % i)
        frames = max(30, int(round(dur * 30)))
        vf = ("scale=1280:720:force_original_aspect_ratio=decrease,"
              "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=#0f2a1d,"
              "zoompan=z='min(1+0.0006*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              ":d=%d:s=1280x720:fps=30,format=yuv420p" % frames)
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", src, "-i", audio,
             "-filter_complex", "[0:v]%s[v];[1:a]apad=whole_dur=%.2f[a]" % (vf, dur),
             "-map", "[v]", "-map", "[a]", "-t", "%.2f" % dur,
             "-c:v", "libx264", "-preset", "medium", "-crf", "20",
             "-c:a", "aac", "-b:a", "128k", part])
        clips.append((part, dur, en_text))
        print("clip %d dur %.1fs %s" % (i, dur, img))

    total = sum(c[1] for c in clips)
    print("total video: %.1fs" % total)
    if not (120 <= total <= 240):
        print("WARNING: total outside 2-4 min target (%.1fs)" % total)

    srt_path = os.path.join(WORK, "subs.srt")
    t = 0.0
    with open(srt_path, "w") as f:
        for i, (_, dur, en) in enumerate(clips):
            f.write("%d\n%s --> %s\n%s\n\n"
                    % (i + 1, srt_time(t + 0.1), srt_time(t + dur - 0.1), en))
            t += dur

    lst = os.path.join(WORK, "concat.txt")
    with open(lst, "w") as f:
        for p, _, _ in clips:
            f.write("file '%s'\n" % p)
    tmp = os.path.join(WORK, "joined.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", lst, "-c", "copy", tmp])
    run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-vf",
         "subtitles=%s:force_style='Fontsize=20,PrimaryColour=&HFFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=1,Shadow=0,MarginV=24'" % srt_path.replace(":", "\\:"),
         "-c:a", "copy", OUT])
    print("VIDEO:", OUT, os.path.getsize(OUT), "bytes,",
          "%.1fs" % probe_dur(OUT))


if __name__ == "__main__":
    main()
