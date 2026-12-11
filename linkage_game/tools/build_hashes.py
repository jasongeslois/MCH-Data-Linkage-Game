#!/usr/bin/env python3
"""Build game/answers.js (salted SHA-256 hashes only) from answers.local.json."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from answers_lib import hash_answer, hash_item, normalize_answer  # noqa: E402


def build(answers_path: Path) -> dict:
    src = json.loads(answers_path.read_text(encoding="utf-8"))
    out = {}
    for level, spec in src["levels"].items():
        salt = f"unmatched-L{level}:"
        mode = spec["mode"]
        decimals = spec.get("decimals")
        if decimals is not None and mode not in ("number", "percent"):
            raise SystemExit(f"level {level}: decimals only applies to number and percent modes")
        try:
            correct = normalize_answer(spec["answer"], mode, decimals)
        except ValueError as e:
            raise SystemExit(f"level {level}: {e}")
        wrong = {}
        for w in spec.get("wrong", []):
            norm = normalize_answer(w["value"], mode, decimals)
            if norm == correct:
                raise SystemExit(f"level {level}: a wrong-feedback value normalizes to the answer")
            wrong[hash_answer(salt, norm)] = w["message"]
        entry = {"salt": salt, "mode": mode}
        if decimals is not None:
            entry["decimals"] = decimals
        entry.update({"hash": hash_answer(salt, correct), "wrong": wrong})
        if mode == "sorted-list":
            entry["items"] = sorted(hash_item(salt, i) for i in correct.split(",") if i)
        out[level] = entry
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data-raw" / "answers.local.json"))
    ap.add_argument("--out", default=str(ROOT / "game" / "answers.js"))
    a = ap.parse_args()
    data = build(Path(a.answers))
    Path(a.out).write_text("window.UM_ANSWERS = " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n",
                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
