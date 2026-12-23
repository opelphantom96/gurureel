#!/usr/bin/env python3
"""Run the strengthened validator (lesson.py, 23 Dec 2026) on the original
25 quiz questions from 25 Nov 2026 (tests/results/lesson-*.json, paired
with extract-*.json material) and write tests/results/validator-v2-old25.json.

Ground truth from tests/test_report.md section 3: exactly 2 defective
questions — pecahan Q3 (two correct options) and siklus-air Q4 (marked
answer imprecise + partly-true distractor). The other 23 are good, so any
problem flagged on them is a false positive.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import lesson as lesson_mod  # noqa: E402

SLUGS = ["fotosintesis", "pencernaan", "pecahan", "gaya-gerak", "siklus-air"]
DEFECTIVE = {("pecahan", 3), ("siklus-air", 4)}


def main():
    per_lesson = {}
    flagged = set()
    for slug in SLUGS:
        with open(os.path.join(HERE, "results", "lesson-%s.json" % slug)) as f:
            les = json.load(f)
        with open(os.path.join(HERE, "results", "extract-%s.json" % slug)) as f:
            mat = json.load(f)
        problems, detail = lesson_mod.validate_detailed(les, mat)
        per_lesson[slug] = {
            "problems": problems,
            "arithmetic_truths": detail.get("arithmetic_truths"),
            "adjudicator": detail.get("adjudicator"),
            "quiz": les.get("quiz"),
        }
        for p in problems:
            # problems are prefixed "soal N ..." for quiz issues
            if p.startswith("soal "):
                flagged.add((slug, int(p.split()[1])))
        print(slug, "problems:", problems)
    caught = sorted(DEFECTIVE & flagged)
    false_positives = sorted(flagged - DEFECTIVE)
    summary = {
        "defective_total": len(DEFECTIVE),
        "defective_caught": len(caught),
        "caught": ["%s Q%d" % c for c in caught],
        "good_total": 25 - len(DEFECTIVE),
        "false_positives": len(false_positives),
        "false_positive_questions": ["%s Q%d" % c for c in false_positives],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    out = {"date": "2026-12-23", "validator": "lesson.py validate_detailed "
           "(arithmetic + adjudicator gpt-4o-mini temp 0 + grounding)",
           "summary": summary, "per_lesson": per_lesson}
    path = os.path.join(HERE, "results", "validator-v2-old25.json")
    with open(path, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
