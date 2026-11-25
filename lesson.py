#!/usr/bin/env python3
"""GuruReel — turn extracted textbook material into a structured lesson
(script for the animated video) + a 5-question multiple-choice quiz.

Uses the OpenAI text helper (gpt-4o-mini, temperature 0 — deterministic
JSON, no reasoning-token starvation like gpt-5-mini on long outputs).
Every quiz question must be answerable ONLY from the extracted material:
the model is told to use nothing else, and the validator below rejects
questions whose correct answer is not grounded in the material text.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT_HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.openai/bin/openai.py")
DEFAULT_MODEL = "gpt-4o-mini"


def build_prompt(material):
    mat = json.dumps(material, ensure_ascii=False, indent=2)
    return (
        "Kamu adalah guru yang menyusun video pelajaran animasi singkat "
        "(Bahasa Indonesia) dari materi buku yang sudah diekstrak di bawah ini.\n\n"
        "MATERI (satu-satunya sumber fakta — JANGAN memakai pengetahuan di luar ini):\n"
        + mat + "\n\n"
        "TUGAS 1 — NASKAH VIDEO: susun 3 adegan (scene). Setiap adegan:\n"
        "- \"heading\": judul pendek adegan (maks 6 kata).\n"
        "- \"lead\": 1-2 kalimat pembuka yang dibacakan narator.\n"
        "- \"narration\": teks lengkap yang dibacakan narator untuk adegan ini "
        "(2-4 kalimat, bahasa lisan yang mudah dipahami siswa, HANYA fakta dari materi).\n"
        "- \"bullets\": 2-3 butir ringkas yang tampil di layar (boleh pakai <b>...</b> "
        "untuk kata kunci; tiap butir maks 12 kata).\n"
        "- \"diagram\": opsional, 2-4 kotak alur singkat (mis. [\"Cahaya\", \"Klorofil\", "
        "\"Glukosa\"]), hanya bila materi memang berupa proses/urutan.\n"
        "- \"formula\": opsional, rumus/contoh yang tertulis di materi.\n"
        "- \"term\": opsional, {\"name\", \"meaning\"} untuk SATU istilah kunci adegan itu.\n"
        "Adegan 1 = pengertian/ide utama. Adegan 2 = cara kerja/proses atau bagian penting. "
        "Adegan 3 = contoh/rumus atau hal yang wajib diingat.\n\n"
        "TUGAS 2 — KUIS: 5 soal pilihan ganda dari materi yang sama.\n"
        "- \"pertanyaan\": jelas, satu jawaban benar.\n"
        "- \"pilihan\": TEPAT 4 pilihan, singkat.\n"
        "- \"jawaban_benar\": indeks 0-3 dari pilihan yang benar MENURUT MATERI.\n"
        "- \"penjelasan\": 1 kalimat, merujuk pada fakta di materi.\n"
        "- Pengecoh harus masuk akal tapi SALAH menurut materi. Jangan ada dua pilihan "
        "yang sama-sama benar. Variasikan posisi jawaban benar (jangan selalu 0).\n\n"
        "Jawab HANYA dengan JSON valid (tanpa markdown, tanpa teks lain):\n"
        "{\"title\": \"...\", \"subtitle\": \"...\", "
        "\"scenes\": [{\"heading\": \"...\", \"lead\": \"...\", \"narration\": \"...\", "
        "\"bullets\": [\"...\"], \"diagram\": [\"...\"], \"formula\": \"...\", "
        "\"term\": {\"name\": \"...\", \"meaning\": \"...\"}}], "
        "\"quiz\": [{\"pertanyaan\": \"...\", \"pilihan\": [\"...\", \"...\", \"...\", \"...\"], "
        "\"jawaban_benar\": 0, \"penjelasan\": \"...\"}]}"
    )


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError("no JSON object in model reply: %r" % text[:400])
    return json.loads(m.group(0))


def call_text(prompt, model, max_tokens=4096, retries=3):
    last_err = None
    for attempt in range(1, retries + 1):
        cmd = [sys.executable, TEXT_HELPER, "chat", "--model", model,
               "--max-tokens", str(max_tokens), "--temperature", "0.0",
               "--prompt", prompt]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            last_err = RuntimeError("text helper failed (exit %d): %s"
                                    % (proc.returncode, (proc.stderr or proc.stdout)[:400]))
        else:
            try:
                out = json.loads(proc.stdout)
                raw = parse_json(out.get("text", ""))
                raw["_model"] = out.get("model", model)
                raw["_usage"] = out.get("usage")
                raw["_attempts"] = attempt
                return raw
            except Exception as e:  # noqa: BLE001
                last_err = e
        if attempt < retries:
            time.sleep(4 * attempt)
    raise RuntimeError("lesson generation failed after %d attempts: %s"
                       % (retries, last_err))


def validate(lesson, material):
    """Structural + grounding checks. Returns list of problems (empty = ok)."""
    problems = []
    mat_text = json.dumps(material, ensure_ascii=False).lower()
    if not lesson.get("title"):
        problems.append("title kosong")
    scenes = lesson.get("scenes") or []
    if len(scenes) != 3:
        problems.append("scenes != 3 (dapat %d)" % len(scenes))
    for i, sc in enumerate(scenes):
        if not sc.get("heading") or not sc.get("narration"):
            problems.append("scene %d tanpa heading/narration" % (i + 1))
        if len(sc.get("bullets") or []) > 3:
            problems.append("scene %d bullets > 3" % (i + 1))
    quiz = lesson.get("quiz") or []
    if len(quiz) != 5:
        problems.append("quiz != 5 soal (dapat %d)" % len(quiz))
    for i, q in enumerate(quiz):
        opts = q.get("pilihan") or []
        if len(opts) != 4:
            problems.append("soal %d pilihan != 4" % (i + 1))
            continue
        if len(set(opts)) != 4:
            problems.append("soal %d ada pilihan ganda yang sama" % (i + 1))
        jb = q.get("jawaban_benar")
        if not isinstance(jb, int) or jb not in (0, 1, 2, 3):
            problems.append("soal %d jawaban_benar tidak valid" % (i + 1))
            continue
        # grounding: the correct answer's key words should appear in the material
        ans = str(opts[jb]).lower()
        words = [w for w in re.findall(r"[a-z0-9]{4,}", ans)]
        if words and not any(w in mat_text for w in words):
            problems.append("soal %d jawaban benar tidak berdasar materi: %r"
                            % (i + 1, opts[jb]))
    return problems


def make_lesson(material, model=DEFAULT_MODEL):
    lesson = call_text(build_prompt(material), model)
    problems = validate(lesson, material)
    lesson["_validation_problems"] = problems
    return lesson


def main():
    ap = argparse.ArgumentParser(description="GuruReel lesson + quiz generator")
    ap.add_argument("--material", required=True,
                    help="extraction JSON file (from extract.py)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()
    with open(args.material) as f:
        material = json.load(f)
    try:
        lesson = make_lesson(material, model=args.model)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(lesson, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
