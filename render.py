#!/usr/bin/env python3
"""GuruReel — render a lesson JSON into an animated MP4 (1280x720, H.264+AAC).

Pipeline (all verified 25 Nov 2026):
  1. Narration per segment via gTTS (Indonesian, free, no key).
  2. Scene durations are DERIVED from real audio lengths (no clipped audio):
     scene_dur = max(8, audio_dur + 1.0); title = max(4, audio+0.5).
  3. Frames captured deterministically with Playwright: renderAt(t) is a
     pure function of t, screenshot at 10 fps (render/render-frames.js).
  4. Audio segments placed sample-accurately with ffmpeg adelay at each
     scene start, mixed, and muxed with the frames.

Usage: python3 render.py --lesson lesson.json --out lesson.mp4 [--workdir DIR]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(HERE, "render")
FPS = 10


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError("FAILED: %s\n%s" % (" ".join(cmd), r.stderr[-1500:]))
    return r


def probe_dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def tts(text, out, retries=3):
    from gtts import gTTS
    last = None
    for attempt in range(1, retries + 1):
        try:
            gTTS(text, lang="id").save(out)
            return probe_dur(out)
        except Exception as e:  # noqa: BLE001
            last = e
            if os.path.exists(out):
                os.unlink(out)
            time.sleep(3 * attempt)
    raise RuntimeError("gTTS failed after %d attempts: %s" % (retries, last))


def render(lesson_path, out_path, workdir=None):
    with open(lesson_path) as f:
        lesson = json.load(f)
    workdir = os.path.abspath(workdir or os.path.splitext(out_path)[0] + "-work")
    out_path = os.path.abspath(out_path)
    frames_dir = os.path.join(workdir, "frames")
    audio_dir = os.path.join(workdir, "audio")
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(audio_dir, exist_ok=True)

    # --- 1. narration segments + durations ---
    segments = []  # (label, text, start_after_scene_index)
    segments.append(("title", "%s. Video pelajaran dari foto halaman buku."
                     % lesson["title"]))
    for sc in lesson["scenes"]:
        segments.append(("scene", sc.get("narration", "")))
    segments.append(("outro", "Selesai. Saatnya kuis! Jawab lima soal dari "
                     "materi ini di aplikasi GuruReel."))

    durs = []
    for i, (label, text) in enumerate(segments):
        mp3 = os.path.join(audio_dir, "seg%02d.mp3" % i)
        d = tts(text, mp3)
        durs.append(d)
        print("  audio %-6s %5.2fs  %s" % (label, d, text[:60]))

    # --- 2. scene durations from audio ---
    title_dur = max(4.0, durs[0] + 0.5)
    scene_durs = [max(8.0, durs[1 + i] + 1.0)
                  for i in range(len(lesson["scenes"]))]
    outro_dur = max(3.0, durs[-1] + 0.5)
    for i, sc in enumerate(lesson["scenes"]):
        sc["dur"] = round(scene_durs[i], 2)
    lesson["_durations"] = {"title": round(title_dur, 2),
                            "scenes": [round(d, 2) for d in scene_durs],
                            "outro": round(outro_dur, 2),
                            "audio": [round(d, 2) for d in durs]}
    total = title_dur + sum(scene_durs) + outro_dur
    lesson["_total_duration"] = round(total, 2)

    lesson_timed = os.path.join(workdir, "lesson-timed.json")
    with open(lesson_timed, "w") as f:
        json.dump(lesson, f, ensure_ascii=False, indent=2)

    # NOTE: scene.html hard-codes title=4s and outro=3s; patch durations here
    # by rewriting those constants in a work copy of the template.
    scene_html = os.path.join(workdir, "scene.html")
    with open(os.path.join(RENDER_DIR, "scene.html")) as f:
        html = f.read()
    html = html.replace("timeline.push({start: t, dur: 4, el: tc,",
                        "timeline.push({start: t, dur: %s, el: tc," % title_dur)
    html = html.replace("t += 4;", "t += %s;" % title_dur)
    html = html.replace("timeline.push({start: t, dur: 3, el: oc,",
                        "timeline.push({start: t, dur: %s, el: oc," % outro_dur)
    html = html.replace("window.__duration = t + 3;",
                        "window.__duration = t + %s;" % outro_dur)
    with open(scene_html, "w") as f:
        f.write(html)

    # --- 3. frame capture (work copy of scene.html carries the timed
    # title/outro durations) ---
    print("capturing frames (%.1fs @ %d fps)..." % (total, FPS))
    run(["node", os.path.join(RENDER_DIR, "render-frames.js"),
         lesson_timed, frames_dir, str(FPS), scene_html],
        cwd=workdir)

    # --- 4. audio mix with per-segment delays ---
    starts = [0.0]
    starts.append(title_dur)
    for d in scene_durs:
        starts.append(starts[-1] + d)
    # starts[i] = start of segment i (title, scenes..., outro)
    inputs = []
    filters = []
    for i in range(len(segments)):
        inputs += ["-i", os.path.join(audio_dir, "seg%02d.mp3" % i)]
        filters.append("[%d:a]adelay=%d|%d[a%d];"
                       % (i, int(starts[i] * 1000), int(starts[i] * 1000), i))
    filters.append("".join("[a%d]" % i for i in range(len(segments)))
                   + "amix=inputs=%d:normalize=0,apad,atrim=0:%f[aout]"
                   % (len(segments), total))
    mixed = os.path.join(workdir, "mixed.m4a")
    run(["ffmpeg", "-y", "-v", "error"] + inputs +
        ["-filter_complex", "".join(filters), "-map", "[aout]",
         "-c:a", "aac", mixed])

    # --- 5. mux ---
    run(["ffmpeg", "-y", "-v", "error",
         "-framerate", str(FPS), "-i",
         os.path.join(frames_dir, "f%05d.jpg"),
         "-i", mixed,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-t", str(total), out_path])
    print("wrote %s (%.1fs)" % (out_path, total))
    return {"out": out_path, "duration": round(total, 2),
            "durations": lesson["_durations"]}


def main():
    ap = argparse.ArgumentParser(description="GuruReel lesson video renderer")
    ap.add_argument("--lesson", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default=None)
    args = ap.parse_args()
    try:
        info = render(args.lesson, args.out, args.workdir)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
