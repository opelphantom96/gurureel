#!/usr/bin/env python3
"""GuruReel — turn extracted textbook material into a structured lesson
(script for the animated video) + a 5-question multiple-choice quiz.

Uses the OpenAI text helper (gpt-4o-mini, temperature 0 — deterministic
JSON, no reasoning-token starvation like gpt-5-mini on long outputs).
Every quiz question must be answerable ONLY from the extracted material:
the model is told to use nothing else, and the validator below rejects
ambiguous questions. A question is valid only when EXACTLY ONE option is
correct according to the material AND that option is the marked
``jawaban_benar``. Validation is layered (23 Dec 2026 strengthening):

1. Deterministic arithmetic — fraction/number equalities inside options
   (e.g. ``1/2 = 2/4``) and simple arithmetic asked in the question are
   evaluated exactly with ``fractions.Fraction``; more than one
   arithmetically-true option (or a marked option that is arithmetically
   false) is a problem, no model involved.
2. Model adjudicator — gpt-4o-mini (temperature 0, same helper) judges
   every option BENAR/SALAH against the material only, WITHOUT being told
   which option is marked correct. A question is flagged when the number
   of BENAR options is not exactly one, or the single BENAR option is not
   the marked one. If the adjudicator fails or returns unusable output,
   the question is flagged "tidak terverifikasi" — never silently passed.
3. Grounding (original check) — the marked answer's key words must appear
   in the material text.

``make_lesson`` spends at most two bounded repair rounds on a flagged
lesson (per-question repair of the flagged questions first, whole-lesson
regeneration with the problems fed back if repair is impossible) and
returns the attempt with the fewest problems, recording
``_validation_problems`` and ``_validation_history``.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT_HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.openai/bin/openai.py")
DEFAULT_MODEL = "gpt-4o-mini"
ADJUDICATOR_MODEL = "gpt-4o-mini"
MAX_REGENERATIONS = 2


def build_prompt(material, feedback=None):
    mat = json.dumps(material, ensure_ascii=False, indent=2)
    prompt = (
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
        "yang sama-sama benar. Variasikan posisi jawaban benar (jangan selalu 0).\n"
        "- PERIKSA SETIAP PENGECOH sebelum menjawab: pengecoh tidak boleh benar "
        "sebagian, tidak boleh dapat dipertahankan siswa sebagai jawaban benar, dan "
        "tidak boleh setara secara aritmetika dengan jawaban benar (mis. untuk soal "
        "pecahan senilai, hitung nilai setiap pilihan — hanya SATU pilihan yang boleh "
        "bernilai benar; pilihan lain harus bernilai BEDA dari pecahan yang ditanyakan). "
        "Jangan pasangkan dua cara yang sama-sama benar sebagai jawaban vs pengecoh "
        "(mis. mengalikan DAN membagi pembilang-penyebut dengan bilangan yang sama "
        "keduanya menghasilkan pecahan senilai). Jawaban benar harus memakai "
        "kata/frasa yang ada di materi.\n\n"
        "Jawab HANYA dengan JSON valid (tanpa markdown, tanpa teks lain):\n"
        "{\"title\": \"...\", \"subtitle\": \"...\", "
        "\"scenes\": [{\"heading\": \"...\", \"lead\": \"...\", \"narration\": \"...\", "
        "\"bullets\": [\"...\"], \"diagram\": [\"...\"], \"formula\": \"...\", "
        "\"term\": {\"name\": \"...\", \"meaning\": \"...\"}}], "
        "\"quiz\": [{\"pertanyaan\": \"...\", \"pilihan\": [\"...\", \"...\", \"...\", \"...\"], "
        "\"jawaban_benar\": 0, \"penjelasan\": \"...\"}]}"
    )
    if feedback:
        prompt += (
            "\n\nPERBAIKAN WAJIB: percobaan sebelumnya ditolak validator dengan "
            "masalah berikut:\n- " + "\n- ".join(feedback) +
            "\nSusun ulang pelajaran + kuis dari materi yang sama dan pastikan "
            "masalah di atas tidak terulang: setiap soal harus punya TEPAT SATU "
            "pilihan benar menurut materi, dan pilihan itulah jawaban_benar-nya."
        )
    return prompt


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
    raise RuntimeError("text call failed after %d attempts: %s"
                       % (retries, last_err))


# ---------------------------------------------------------------------------
# Layer 1: deterministic arithmetic (exact, via Fraction)
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"\s*(?:(\d+(?:[.,]\d+)?)|([+\-*/x×:()]))")


def _eval_arith(expr):
    """Evaluate a pure arithmetic string to a Fraction, or None.

    Accepts integers, decimals (``0,5`` / ``0.5``), fractions (``a/b`` is
    division), ``+ - * x × : /`` and parentheses. Anything else (words,
    units, stray characters) returns None — never guess.
    """
    if expr is None:
        return None
    s = str(expr).strip().strip(".")
    if not s or not re.search(r"\d", s):
        return None
    tokens = []
    pos = 0
    while pos < len(s):
        if s[pos].isspace():
            pos += 1
            continue
        m = _TOKEN_RE.match(s, pos)
        if not m or m.end() == pos:
            return None
        pos = m.end()
        num, op = m.group(1), m.group(2)
        if num is not None:
            tokens.append(Fraction(num.replace(",", ".")))
        else:
            tokens.append({"x": "*", "×": "*", ":": "/"}.get(op, op))
    if not tokens:
        return None

    idx = [0]

    def peek():
        return tokens[idx[0]] if idx[0] < len(tokens) else None

    def parse_expr():
        val = parse_term()
        while peek() in ("+", "-"):
            op = tokens[idx[0]]
            idx[0] += 1
            rhs = parse_term()
            val = val + rhs if op == "+" else val - rhs
        return val

    def parse_term():
        val = parse_factor()
        while peek() in ("*", "/"):
            op = tokens[idx[0]]
            idx[0] += 1
            rhs = parse_factor()
            if op == "/":
                if rhs == 0:
                    raise ZeroDivisionError
                val = val / rhs
            else:
                val = val * rhs
        return val

    def parse_factor():
        tok = peek()
        if tok == "(":
            idx[0] += 1
            val = parse_expr()
            if peek() != ")":
                raise ValueError("unbalanced parenthesis")
            idx[0] += 1
            return val
        if tok == "-":
            idx[0] += 1
            return -parse_factor()
        if tok == "+":
            idx[0] += 1
            return parse_factor()
        if isinstance(tok, Fraction):
            idx[0] += 1
            return tok
        raise ValueError("unexpected token %r" % (tok,))

    try:
        result = parse_expr()
    except (ValueError, ZeroDivisionError, IndexError):
        return None
    if idx[0] != len(tokens):
        return None
    return result


def _word_operators(text):
    text = re.sub(r"\bditambah\b", "+", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdikurang(?:i)?\b", "-", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdikali\b", "*", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdibagi\b", "/", text, flags=re.IGNORECASE)
    return text


def option_arith_truth(question, option):
    """True/False if the option's arithmetic truth is decidable, else None.

    Decidable cases:
    - the option itself is an equality/chain (``1/2 = 2/4``, also
      ``1/2 senilai dengan 2/4`` / ``sama dengan`` / ``setara dengan``);
    - the option is a pure number/fraction and the question asks for the
      result of an explicit ``+``/``-``/``*`` expression
      (``Apa hasil dari 1/2 + 1/4?`` -> option ``3/4``).
    """
    opt = str(option).strip()
    normalized = re.sub(r"\b(senilai|sama|setara)\s+dengan\b", "=", opt,
                        flags=re.IGNORECASE)
    normalized = _word_operators(normalized)
    if "=" in normalized:
        values = [_eval_arith(part) for part in normalized.split("=")]
        if any(v is None for v in values):
            return None
        return all(v == values[0] for v in values)
    opt_val = _eval_arith(opt)
    if opt_val is None:
        return None
    q = _word_operators(str(question or ""))
    # "Mana yang merupakan contoh pecahan senilai dari 1/2?" -> only options
    # whose value equals 1/2 are arithmetically correct.
    m = re.search(r"\b(?:senilai|sama|setara)(?:\s+dengan|\s+dari)?\s+"
                  r"(\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?)", q, flags=re.IGNORECASE)
    if m:
        target = _eval_arith(m.group(1))
        if target is not None:
            return opt_val == target
    candidates = re.findall(r"[\d][\d\s+\-*/x×:().,]*[\d)]", q)
    exprs = [c for c in candidates if re.search(r"[+\-*×]", c)]
    if not exprs:
        return None
    expr = max(exprs, key=len)
    q_val = _eval_arith(expr)
    if q_val is None:
        return None
    return opt_val == q_val


def arithmetic_problems(quiz):
    """Flag questions where arithmetic alone proves ambiguity/wrong marking."""
    problems = []
    detail = []
    for i, q in enumerate(quiz):
        opts = q.get("pilihan") or []
        jb = q.get("jawaban_benar")
        truths = [option_arith_truth(q.get("pertanyaan"), o) for o in opts]
        detail.append(truths)
        if not any(t is not None for t in truths):
            continue
        true_idx = [j for j, t in enumerate(truths) if t is True]
        if len(true_idx) > 1:
            problems.append(
                "soal %d ambigu aritmetika: %d pilihan bernilai benar (%s)"
                % (i + 1, len(true_idx),
                   ", ".join("%d=%r" % (j, opts[j]) for j in true_idx)))
        elif len(true_idx) == 1 and isinstance(jb, int) and true_idx[0] != jb:
            problems.append(
                "soal %d jawaban ditandai salah secara aritmetika: yang benar "
                "pilihan %d (%r), ditandai %d" % (i + 1, true_idx[0],
                                                  opts[true_idx[0]], jb))
        elif (isinstance(jb, int) and 0 <= jb < len(truths)
              and truths[jb] is False):
            problems.append(
                "soal %d jawaban ditandai bernilai salah secara aritmetika: %r"
                % (i + 1, opts[jb]))
        elif not true_idx and all(t is False for t in truths if t is not None) \
                and len([t for t in truths if t is not None]) == len(opts):
            problems.append(
                "soal %d tidak ada pilihan yang benar secara aritmetika" % (i + 1))
    return problems, detail


# ---------------------------------------------------------------------------
# Layer 2: model adjudicator (gpt-4o-mini, temperature 0)
# ---------------------------------------------------------------------------

def _material_for_judging(material):
    keys = ("judul", "mata_pelajaran", "ringkasan", "poin_penting",
            "istilah", "rumus_atau_contoh", "teks_terbaca")
    slim = {k: material[k] for k in keys if material.get(k)}
    return slim or material


def build_adjudicator_prompt(material, quiz):
    mat = json.dumps(_material_for_judging(material),
                     ensure_ascii=False, indent=2)
    lines = []
    for i, q in enumerate(quiz):
        lines.append("Soal %d: %s" % (i + 1, q.get("pertanyaan", "")))
        for j, opt in enumerate(q.get("pilihan") or []):
            lines.append("  %d. %s" % (j, opt))
    questions = "\n".join(lines)
    return (
        "Kamu adalah pemeriksa kuis yang ketat. Di bawah ini ada MATERI dan "
        "soal-soal pilihan ganda. Untuk SETIAP pilihan, nilai BENAR atau SALAH "
        "sebagai jawaban atas pertanyaannya, HANYA berdasarkan materi.\n\n"
        "ATURAN PENILAIAN:\n"
        "- BENAR = pilihan itu adalah jawaban yang benar atas pertanyaan "
        "menurut materi, termasuk yang dapat diturunkan secara logis atau "
        "aritmetika langsung dari materi (mis. kesetaraan pecahan dihitung "
        "persis: 1/5 = 2/10 itu BENAR). Bila sebuah pengecoh sebenarnya juga "
        "dapat dipertahankan siswa sebagai jawaban benar — walau hanya "
        "sebagian — tandai BENAR; tugasmu menemukan soal ambigu.\n"
        "- SALAH = pilihan bertentangan dengan materi, tidak didukung materi, "
        "menyesatkan, atau hanya menyebut aspek lain yang tidak menjawab "
        "pertanyaan (mis. pertanyaan meminta pengertian, pilihan hanya "
        "menyebut satu tahap prosesnya — itu SALAH).\n"
        "- Untuk soal proses/tahapan: BENAR hanya hasil LANGSUNG dari tahap "
        "yang ditanyakan. Tahap berikutnya dalam proses yang sama (yang baru "
        "terjadi setelah proses lain) adalah SALAH untuk soal itu, walau "
        "tahap tersebut sendiri memang ada di materi.\n"
        "- Jangan memakai pengetahuan di luar materi. Jangan menebak pilihan "
        "mana yang 'dimaksud' pembuat soal; nilai apa adanya.\n\n"
        "MATERI:\n" + mat + "\n\nSOAL:\n" + questions + "\n\n"
        "Jawab HANYA dengan JSON valid (tanpa markdown, tanpa teks lain), "
        "satu entri per soal, \"pilihan\" berisi tepat 4 nilai \"BENAR\"/\"SALAH\" "
        "sesuai urutan pilihan 0-3:\n"
        "{\"soal\": [{\"nomor\": 1, \"pilihan\": [\"BENAR\", \"SALAH\", \"SALAH\", "
        "\"SALAH\"], \"alasan\": \"singkat\"}]}"
    )


def adjudicate(material, quiz, model=ADJUDICATOR_MODEL):
    """Return (verdicts, error). verdicts = list per question of
    [bool, bool, bool, bool] (True = BENAR), or None on failure."""
    try:
        raw = call_text(build_adjudicator_prompt(material, quiz), model,
                        max_tokens=2048, retries=2)
    except Exception as e:  # noqa: BLE001
        return None, "adjudikator gagal dipanggil: %s" % str(e)[:300]
    entries = raw.get("soal")
    if not isinstance(entries, list) or len(entries) != len(quiz):
        return None, "output adjudikator tidak lengkap (%r entri, butuh %d)" % (
            len(entries) if isinstance(entries, list) else type(entries).__name__,
            len(quiz))
    verdicts = []
    reasons = []
    for i, entry in enumerate(entries):
        pilihan = entry.get("pilihan") if isinstance(entry, dict) else None
        if not isinstance(pilihan, list) or len(pilihan) != 4:
            return None, "output adjudikator soal %d tidak punya 4 penilaian" % (i + 1)
        row = []
        for v in pilihan:
            if isinstance(v, bool):
                row.append(v)
            elif str(v).strip().upper() == "BENAR":
                row.append(True)
            elif str(v).strip().upper() == "SALAH":
                row.append(False)
            else:
                return None, ("output adjudikator soal %d berisi nilai tak "
                              "dikenal: %r" % (i + 1, v))
        verdicts.append(row)
        reasons.append(str(entry.get("alasan", ""))[:300])
    return {"verdicts": verdicts, "reasons": reasons,
            "model": raw.get("_model", model), "usage": raw.get("_usage")}, None


def adjudicator_problems(material, quiz, model=ADJUDICATOR_MODEL):
    result, error = adjudicate(material, quiz, model=model)
    if error is not None:
        problems = ["soal %d tidak terverifikasi adjudikator (%s)"
                    % (i + 1, error) for i in range(len(quiz))]
        return problems, {"error": error}
    problems = []
    for i, q in enumerate(quiz):
        opts = q.get("pilihan") or []
        jb = q.get("jawaban_benar")
        true_idx = [j for j, v in enumerate(result["verdicts"][i]) if v]
        if len(true_idx) != 1:
            problems.append(
                "soal %d ambigu menurut adjudikator: %d pilihan BENAR (%s) — %s"
                % (i + 1, len(true_idx),
                   ", ".join("%d=%r" % (j, opts[j]) for j in true_idx) or "tidak ada",
                   result["reasons"][i]))
        elif isinstance(jb, int) and true_idx[0] != jb:
            problems.append(
                "soal %d jawaban ditandai bukan yang BENAR menurut adjudikator: "
                "yang BENAR pilihan %d (%r), ditandai %d — %s"
                % (i + 1, true_idx[0], opts[true_idx[0]], jb,
                   result["reasons"][i]))
    return problems, result


# ---------------------------------------------------------------------------
# Full validation
# ---------------------------------------------------------------------------

def validate_detailed(lesson, material, adjudicate_quiz=True,
                      adjudicator_model=ADJUDICATOR_MODEL):
    """Structural + grounding + arithmetic + adjudicator checks.

    Returns (problems, detail). A quiz question is valid only when exactly
    one option is correct according to the material and that option is the
    marked ``jawaban_benar``; every layer that can prove otherwise (or
    cannot verify) adds a problem string.
    """
    problems = []
    detail = {}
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
    structurally_ok = True
    for i, q in enumerate(quiz):
        opts = q.get("pilihan") or []
        if len(opts) != 4:
            problems.append("soal %d pilihan != 4" % (i + 1))
            structurally_ok = False
            continue
        normalized = [re.sub(r"\s+", " ", str(o).strip().lower()) for o in opts]
        if len(set(normalized)) != 4:
            problems.append("soal %d ada pilihan ganda yang sama" % (i + 1))
        jb = q.get("jawaban_benar")
        if not isinstance(jb, int) or jb not in (0, 1, 2, 3):
            problems.append("soal %d jawaban_benar tidak valid" % (i + 1))
            structurally_ok = False
            continue
        # grounding: the correct answer's key words should appear in the material
        ans = str(opts[jb]).lower()
        words = [w for w in re.findall(r"[a-z0-9]{4,}", ans)]
        if words and not any(w in mat_text for w in words):
            problems.append("soal %d jawaban benar tidak berdasar materi: %r"
                            % (i + 1, opts[jb]))
    if quiz and structurally_ok:
        arith_problems, arith_detail = arithmetic_problems(quiz)
        problems.extend(arith_problems)
        detail["arithmetic_truths"] = arith_detail
        if adjudicate_quiz:
            adj_problems, adj_detail = adjudicator_problems(
                material, quiz, model=adjudicator_model)
            problems.extend(adj_problems)
            detail["adjudicator"] = adj_detail
    elif quiz:
        detail["note"] = "lapisan aritmetika/adjudikator dilewati: struktur kuis rusak"
    return problems, detail


def validate(lesson, material, adjudicate_quiz=True,
             adjudicator_model=ADJUDICATOR_MODEL):
    """Backward-compatible wrapper: returns list of problems (empty = ok)."""
    problems, _detail = validate_detailed(
        lesson, material, adjudicate_quiz=adjudicate_quiz,
        adjudicator_model=adjudicator_model)
    return problems


def _flagged_questions(problems):
    flagged = []
    for p in problems:
        m = re.match(r"soal (\d+)\b", p)
        if m and int(m.group(1)) not in flagged:
            flagged.append(int(m.group(1)))
    return flagged


def build_repair_prompt(material, quiz, flagged, problems):
    mat = json.dumps(_material_for_judging(material),
                     ensure_ascii=False, indent=2)
    old = []
    for n in flagged:
        q = quiz[n - 1]
        old.append("Soal %d lama: %s | pilihan: %s | jawaban_benar: %s"
                   % (n, q.get("pertanyaan"), q.get("pilihan"),
                      q.get("jawaban_benar")))
    return (
        "Kamu adalah guru yang MEMPERBAIKI soal kuis yang ditolak validator "
        "karena ambigu. Buat soal PENGGANTI yang benar-benar baru (pertanyaan "
        "dan pilihan berbeda dari soal lama; boleh topik yang sama) untuk "
        "setiap soal yang ditandai, HANYA dari materi di bawah ini.\n\n"
        "MATERI (satu-satunya sumber fakta):\n" + mat + "\n\n"
        "SOAL LAMA YANG DITOLAK:\n" + "\n".join(old) + "\n\n"
        "MASALAH VALIDATOR:\n- " + "\n- ".join(problems) + "\n\n"
        "ATURAN SOAL PENGGANTI:\n"
        "- TEPAT SATU pilihan benar menurut materi, dan pilihan itulah "
        "\"jawaban_benar\" (indeks 0-3).\n"
        "- Setiap pengecoh harus SALAH mutlak menurut materi: tidak benar "
        "sebagian, tidak dapat dipertahankan siswa, tidak setara secara "
        "aritmetika dengan jawaban benar. Hitung nilai setiap pilihan "
        "pecahan/angka sebelum menjawab.\n"
        "- Jangan pasangkan dua cara yang sama-sama benar sebagai jawaban "
        "vs pengecoh (mis. mengalikan vs membagi pembilang-penyebut dengan "
        "bilangan yang sama).\n"
        "- Jawaban benar memakai kata/frasa yang ada di materi. "
        "\"penjelasan\" 1 kalimat merujuk fakta materi.\n\n"
        "Jawab HANYA dengan JSON valid (tanpa markdown), \"quiz\" berisi "
        "tepat %d soal pengganti sesuai urutan soal yang ditandai:\n"
        "{\"quiz\": [{\"pertanyaan\": \"...\", \"pilihan\": [\"...\", \"...\", "
        "\"...\", \"...\"], \"jawaban_benar\": 0, \"penjelasan\": \"...\"}]}"
        % len(flagged)
    )


def _repair_flagged(material, lesson, problems, model):
    """Ask the model to rewrite only the flagged questions; return a new
    lesson dict with replacements spliced in, or raise on unusable output."""
    quiz = lesson.get("quiz") or []
    flagged = [n for n in _flagged_questions(problems) if 1 <= n <= len(quiz)]
    if not flagged or len(quiz) != 5:
        raise ValueError("tidak ada soal terflag yang bisa diperbaiki per-soal")
    raw = call_text(build_repair_prompt(material, quiz, flagged, problems),
                    model, max_tokens=2048, retries=2)
    replacements = raw.get("quiz")
    if not isinstance(replacements, list) or len(replacements) != len(flagged):
        raise ValueError("output perbaikan tidak berisi %d soal" % len(flagged))
    new_quiz = list(quiz)
    for n, repl in zip(flagged, replacements):
        opts = repl.get("pilihan") if isinstance(repl, dict) else None
        jb = repl.get("jawaban_benar") if isinstance(repl, dict) else None
        if (not repl.get("pertanyaan") or not isinstance(opts, list)
                or len(opts) != 4 or jb not in (0, 1, 2, 3)):
            raise ValueError("soal pengganti untuk soal %d tidak valid" % n)
        new_quiz[n - 1] = repl
    repaired = dict(lesson)
    repaired["quiz"] = new_quiz
    repaired["_model"] = raw.get("_model", model)
    repaired["_usage"] = raw.get("_usage")
    return repaired


def make_lesson(material, model=DEFAULT_MODEL,
                max_regenerations=MAX_REGENERATIONS):
    """Generate a lesson; if validation flags problems, spend at most
    ``max_regenerations`` bounded repair rounds — per-question repair of
    the flagged questions first (whole-lesson regeneration with the
    problems fed back if repair is impossible) — and return the attempt
    with the fewest problems. Never loops unboundedly."""
    history = []
    best = None
    best_problems = None

    def record(kind, lesson, problems, detail):
        history.append({
            "attempt": len(history) + 1,
            "kind": kind,
            "problems": problems,
            "model": lesson.get("_model", model),
            "usage": lesson.get("_usage"),
            "adjudicator": detail.get("adjudicator"),
            "arithmetic_truths": detail.get("arithmetic_truths"),
        })

    lesson = call_text(build_prompt(material), model)
    problems, detail = validate_detailed(lesson, material)
    record("generation", lesson, problems, detail)
    best, best_problems = lesson, problems

    rounds = 0
    while problems and rounds < max_regenerations:
        rounds += 1
        try:
            candidate = _repair_flagged(material, lesson, problems, model)
            kind = "question-repair"
        except Exception as repair_err:  # noqa: BLE001
            history.append({"attempt": len(history) + 1,
                            "kind": "question-repair-failed",
                            "problems": problems,
                            "error": str(repair_err)[:300]})
            candidate = call_text(build_prompt(material, feedback=problems),
                                  model)
            kind = "regeneration"
        cand_problems, cand_detail = validate_detailed(candidate, material)
        record(kind, candidate, cand_problems, cand_detail)
        lesson, problems = candidate, cand_problems
        if len(problems) < len(best_problems):
            best, best_problems = lesson, problems

    best["_validation_problems"] = best_problems
    best["_validation_history"] = history
    best["_validation_attempts"] = len(
        [h for h in history if h["kind"] != "question-repair-failed"])
    return best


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
