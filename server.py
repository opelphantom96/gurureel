#!/usr/bin/env python3
"""GuruReel demo server — Python standard library only, no dependencies.

  python3 server.py [--port 8000]

Flow: foto halaman buku -> ekstrak materi (vision gpt-5-mini)
  -> susun naskah + kuis (gpt-4o-mini) -> render video animasi (Playwright
  frames + gTTS + ffmpeg, di background) -> putar video + kerjakan kuis.

Routes:
  GET  /                        -> static/index.html
  GET  /static/...              -> static files (samples, app.js, styles.css)
  GET  /lessons/<id>.mp4        -> rendered lesson video
  GET  /lessons/<id>.json       -> lesson metadata (material + lesson + quiz)
  GET  /api/health              -> {"ok": true}
  GET  /api/samples             -> 5 sample book pages
  GET  /api/lessons             -> registry of rendered lessons
  POST /api/extract             -> multipart field "photo" (JPEG/PNG, max 8 MB)
                                   -> extraction JSON (or 502 on AI failure)
  POST /api/lesson              -> JSON {"material": {...}} -> lesson+quiz JSON
  POST /api/render              -> JSON {"lesson": {...}, "material": {...}}
                                   -> {"job_id": ...} (202, renders in background)
  GET  /api/render/<job_id>     -> {"status": "rendering"|"done"|"error", ...}

No accounts are created, no payment is involved. AI calls use the existing
custom.openai mini-models connection (paid from the user's $50 Qodo credit).
"""
import argparse
import cgi
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
LESSONS = os.path.join(HERE, "lessons")
MAX_BYTES = 8 * 1024 * 1024

JOBS = {}          # job_id -> {"status":..., "lesson_id":..., "error":..., "started":...}
JOBS_LOCK = threading.Lock()


def load_registry():
    path = os.path.join(LESSONS, "registry.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"lessons": []}


def save_registry(reg):
    with open(os.path.join(LESSONS, "registry.json"), "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)


def run_render_job(job_id, lesson, material):
    """Background thread: render.py -> MP4, then register the lesson."""
    lesson_id = time.strftime("%Y%m%d-%H%M%S") + "-" + job_id[:6]
    lesson_dir = os.path.join(LESSONS, lesson_id)
    os.makedirs(lesson_dir, exist_ok=True)
    # lesson.json = wrapped (material + lesson) for the app;
    # lesson-only.json = what render.py consumes.
    with open(os.path.join(lesson_dir, "lesson.json"), "w") as f:
        json.dump({"material": material, "lesson": lesson},
                  f, ensure_ascii=False, indent=2)
    lesson_only = os.path.join(lesson_dir, "lesson-only.json")
    with open(lesson_only, "w") as f:
        json.dump(lesson, f, ensure_ascii=False, indent=2)
    out_path = os.path.join(lesson_dir, "video.mp4")
    workdir = os.path.join(lesson_dir, "work")
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "render.py"),
             "--lesson", lesson_only,
             "--out", out_path, "--workdir", workdir],
            capture_output=True, text=True, timeout=900)
        # render.py expects a lesson-only file; write it before running
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip()[-500:] or "render.py gagal")
        reg = load_registry()
        reg["lessons"].append({
            "id": lesson_id,
            "title": lesson.get("title", "?"),
            "subtitle": lesson.get("subtitle", ""),
            "video": "/lessons/%s/video.mp4" % lesson_id,
            "created": time.strftime("%Y-%m-%d %H:%M WIB"),
        })
        save_registry(reg)
        with JOBS_LOCK:
            JOBS[job_id] = {"status": "done", "lesson_id": lesson_id,
                            "video": "/lessons/%s/video.mp4" % lesson_id}
    except Exception as e:  # noqa: BLE001
        with JOBS_LOCK:
            JOBS[job_id] = {"status": "error", "error": str(e)[:500]}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC, **kw)

    def log_message(self, fmt, *args):
        sys.stderr.write("[gurureel] " + fmt % args + "\n")

    def _send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2 * 1024 * 1024:
            return None
        try:
            return json.loads(self.rfile.read(n))
        except (ValueError, UnicodeDecodeError):
            return None

    def do_GET(self):
        if self.path == "/api/health":
            return self._send_json(200, {"ok": True, "app": "GuruReel",
                                         "version": "1.0.0"})
        if self.path == "/api/samples":
            with open(os.path.join(STATIC, "samples", "manifest.json")) as f:
                man = json.load(f)
            for p in man:
                p["image"] = "/static/samples/%s.png" % p["id"]
            return self._send_json(200, {"samples": man})
        if self.path == "/api/lessons":
            return self._send_json(200, load_registry())
        if self.path.startswith("/api/render/"):
            job_id = self.path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
            if not job:
                return self._send_json(404, {"error": "job tidak ditemukan"})
            return self._send_json(200, job)
        if self.path.startswith("/lessons/"):
            # serve lesson files from LESSONS dir
            rel = self.path[len("/lessons/"):]
            if ".." in rel or rel.startswith("/"):
                return self._send_json(400, {"error": "path tidak valid"})
            full = os.path.join(LESSONS, rel)
            if not os.path.isfile(full):
                return self._send_json(404, {"error": "file tidak ditemukan"})
            ctype = "video/mp4" if full.endswith(".mp4") else "application/json"
            with open(full, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path.startswith("/static/"):
            # SimpleHTTPRequestHandler serves relative to STATIC already,
            # so strip the /static prefix before delegating.
            self.path = self.path[len("/static"):]
            return super().do_GET()
        return super().do_GET()

    def do_POST(self):
        if self.path == "/api/extract":
            return self._handle_extract()
        if self.path == "/api/lesson":
            body = self._read_json_body()
            if not body or "material" not in body:
                return self._send_json(400, {"error": "body JSON butuh {material}"})
            try:
                import lesson as lesson_mod
                result = lesson_mod.make_lesson(body["material"])
            except Exception as e:  # noqa: BLE001
                return self._send_json(502, {"error": "Penyusunan pelajaran gagal: %s" % str(e)[:300]})
            return self._send_json(200, result)
        if self.path == "/api/render":
            body = self._read_json_body()
            if not body or "lesson" not in body:
                return self._send_json(400, {"error": "body JSON butuh {lesson}"})
            job_id = uuid.uuid4().hex[:12]
            with JOBS_LOCK:
                JOBS[job_id] = {"status": "rendering", "started": time.time()}
            t = threading.Thread(target=run_render_job,
                                 args=(job_id, body["lesson"],
                                       body.get("material") or {}),
                                 daemon=True)
            t.start()
            return self._send_json(202, {"job_id": job_id})
        return self._send_json(404, {"error": "unknown route"})

    def _handle_extract(self):
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            return self._send_json(400, {"error": "harus multipart/form-data dengan field 'photo'"})
        form = cgi.FieldStorage(fp=self.rfile, headers=self.headers,
                                environ={"REQUEST_METHOD": "POST",
                                         "CONTENT_TYPE": ctype})
        if "photo" not in form:
            return self._send_json(400, {"error": "field 'photo' tidak ditemukan"})
        item = form["photo"]
        data = item.file.read()
        if len(data) > MAX_BYTES:
            return self._send_json(413, {"error": "foto terlalu besar (maks 8 MB)"})
        if len(data) < 1000:
            return self._send_json(400, {"error": "file terlalu kecil / bukan foto"})
        ext = ".jpg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            ext = ".png"
        elif data[:3] != b"\xff\xd8\xff":
            return self._send_json(400, {"error": "file bukan JPEG/PNG"})
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            proc = subprocess.run(
                [sys.executable, os.path.join(HERE, "extract.py"),
                 "--image", tmp_path],
                capture_output=True, text=True, timeout=300)
        finally:
            os.unlink(tmp_path)
        if proc.returncode != 0:
            return self._send_json(502, {
                "error": "Ekstraksi AI tidak tersedia saat ini: %s"
                         % (proc.stderr.strip()[:300] or "vision helper gagal"),
                "hint": "Periksa koneksi / kredit API, lalu coba lagi. "
                        "GuruReel tidak akan mengarang materi tanpa model."})
        try:
            result = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return self._send_json(502, {"error": "Jawaban model tidak bisa dibaca."})
        if result.get("judul") == "bukan_halaman_buku":
            return self._send_json(200, dict(result, bukan_buku=True))
        return self._send_json(200, result)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    os.makedirs(LESSONS, exist_ok=True)
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print("GuruReel jalan di http://%s:%d/  (Ctrl+C untuk berhenti)"
          % (args.host, args.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBerhenti.")


if __name__ == "__main__":
    main()
