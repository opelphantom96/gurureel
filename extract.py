#!/usr/bin/env python3
"""GuruReel — extract lesson material from a photo of a textbook page.

Calls the OpenAI vision helper (gpt-4o-mini, detail high) and returns
validated structured JSON. The original primary model gpt-5-mini was
deprecated by OpenAI (observed 23 Dec 2026: model_not_found on every call,
extraction silently fell back to gpt-4o-mini after 3 wasted retries), so
gpt-4o-mini is now the default; see tests/test_report.md retest section. The model is instructed to
extract ONLY what is visible on the page; nothing invented.

Output (stdout JSON):
  {"judul": "...", "mata_pelajaran": "...",
   "ringkasan": "1-2 kalimat",
   "poin_penting": ["...", ...],
   "istilah": [{"istilah": "...", "arti": "..."}, ...],
   "rumus_atau_contoh": ["...", ...],
   "teks_terbaca": "transkrip kasar halaman",
   "model": "...", "usage": {...}}
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
VISION_HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.openai/bin/openai-vision.py")
DEFAULT_MODEL = "gpt-4o-mini"

PROMPT = """Kamu adalah asisten yang mengekstrak materi pelajaran dari SATU foto halaman buku paket sekolah (Bahasa Indonesia).

TUGAS: baca halaman itu dengan teliti dan ekstrak materinya ke JSON terstruktur.

ATURAN KERAS:
1. Ekstrak HANYA apa yang benar-benar tertulis/terlihat di halaman. JANGAN menambah fakta dari pengetahuanmu sendiri. Bila sesuatu tidak ada di halaman, jangan ditulis.
2. "poin_penting": 5-8 butir, masing-masing satu kalimat lengkap yang setia pada isi halaman (bukan ringkasan bebas).
3. "istilah": istilah kunci beserta artinya SEPERTI yang dijelaskan di halaman (maks 6). Bila halaman tidak menjelaskan artinya, tulis arti singkat yang tersirat dari kalimat di halaman — jangan definisi dari luar.
4. "rumus_atau_contoh": rumus / contoh soal / contoh angka yang tertulis di halaman (boleh kosong []).
5. "teks_terbaca": transkrip teks utama halaman (paragraf + kotak "Hal penting"), sedekat mungkin dengan aslinya.
6. Bila foto BUKAN halaman buku (mis. foto daun, selfie, layar kosong), jawab judul "bukan_halaman_buku" dan isi list kosong.

Jawab HANYA dengan JSON valid (tanpa markdown, tanpa teks lain):
{"judul": "...", "mata_pelajaran": "...", "ringkasan": "...",
 "poin_penting": ["...", "..."],
 "istilah": [{"istilah": "...", "arti": "..."}],
 "rumus_atau_contoh": ["..."],
 "teks_terbaca": "..."}
"""


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError("no JSON object in model reply: %r" % text[:400])
    return json.loads(m.group(0))


def extract(image_path, detail="high", model=DEFAULT_MODEL, max_tokens=4096,
            retries=3):
    """Call vision with retries: gpt-5-mini occasionally returns empty text
    on a first attempt (observed 25 Nov 2026, 4 consecutive empties after a
    good call, then success on retry) — never treat an empty reply as a
    result, retry with a short pause instead.
    Root cause found 25 Nov: max_completion_tokens=2048 is too tight —
    gpt-5-mini reasoning can eat the whole budget and leave 0 output
    tokens. 4096 fixes it. If the primary model still fails after retries,
    fall back to gpt-4o-mini (no reasoning tokens, deterministic)."""
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            cmd = [sys.executable, VISION_HELPER, "--model", model,
                   "--detail", detail, "--max-tokens", str(max_tokens),
                   "--image", image_path, "--prompt", PROMPT]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if proc.returncode != 0:
                raise RuntimeError("vision helper failed (exit %d): %s"
                                   % (proc.returncode, (proc.stderr or proc.stdout)[:500]))
            out = json.loads(proc.stdout)
            raw = parse_json(out.get("text", ""))
            result = {
                "judul": raw.get("judul", ""),
                "mata_pelajaran": raw.get("mata_pelajaran", ""),
                "ringkasan": raw.get("ringkasan", ""),
                "poin_penting": list(raw.get("poin_penting") or []),
                "istilah": list(raw.get("istilah") or []),
                "rumus_atau_contoh": list(raw.get("rumus_atau_contoh") or []),
                "teks_terbaca": raw.get("teks_terbaca", ""),
                "model": out.get("model", model),
                "usage": out.get("usage"),
                "attempts": attempt,
            }
            return result
        except Exception as e:  # noqa: BLE001
            last_err = e
            if attempt < retries:
                time.sleep(5 * attempt)
    if model != "gpt-4o-mini":
        try:
            return extract(image_path, detail=detail, model="gpt-4o-mini",
                           max_tokens=2048, retries=2)
        except Exception as e:  # noqa: BLE001
            last_err = e
    raise RuntimeError("vision extraction failed after %d attempts: %s"
                       % (retries, last_err))


def main():
    ap = argparse.ArgumentParser(description="GuruReel vision extraction")
    ap.add_argument("--image", required=True)
    ap.add_argument("--detail", default="high", choices=["high", "low", "auto"])
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--max-tokens", type=int, default=4096)
    args = ap.parse_args()
    try:
        result = extract(args.image, detail=args.detail, model=args.model,
                         max_tokens=args.max_tokens)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
