#!/usr/bin/env python3
"""Fail if any shipped file contains an answer in plaintext.

Answer values are read at runtime from answers.local.json; none are typed here.
Usage: check_no_plaintext.py [--answers PATH] [paths...]
"""
import argparse
import base64
import fnmatch
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from answers_lib import normalize_answer  # noqa: E402

SKIP_DIRS = {(Path("data")), (Path("_site") / "data")}


LIST_WINDOW = 120
_TAG = re.compile(r"<[^>]*>")
_AND = re.compile(r"\band\b", re.I)


def _list_hits(text: str, items: list) -> list:
    """Offsets where all list items sit close together in any order.

    Items must be separated only by non-alphanumerics, tags or the word "and".
    One linear pass over the item occurrences, so it is fast for any n.
    """
    alts = "|".join(re.escape(i) for i in sorted(set(items), key=len, reverse=True))
    rx = re.compile(r"(?<![A-Za-z0-9])(" + alts + r")(?![A-Za-z0-9])", re.I)
    want = {i.lower() for i in items}
    hits, run = [], []

    for m in rx.finditer(text):
        if run:
            gap = _AND.sub("", _TAG.sub("", text[run[-1].end():m.start()]))
            if len(gap) > LIST_WINDOW or re.search(r"[A-Za-z0-9]", gap):
                run.clear()
        run.append(m)
        # Check every window ending here: trim from the left to the window size.
        while len(run) > 1 and run[-1].end() - run[0].start() > LIST_WINDOW:
            run.pop(0)
        if run[-1].end() - run[0].start() <= LIST_WINDOW \
                and {r.group(1).lower() for r in run} >= want:
            hits.append(run[0].start())
    return hits


def _patterns(levels: dict):
    """Return (regex patterns, list checks)."""
    pats, lists = [], []
    for level, spec in levels.items():
        mode = spec["mode"]
        val = normalize_answer(spec["answer"], mode, spec.get("decimals"))
        if mode == "sorted-list":
            lists.append((f"L{level} list", [i for i in val.split(",") if i]))
        elif mode == "number" and re.fullmatch(r"\d{4,}", val):
            # A long count, with or without thousands separators; not in a
            # date and not a rate ("per 1,234").
            groups = f"{int(val):,}"
            body = r",?".join(re.escape(g) for g in groups.split(","))
            pats.append((f"L{level} count", re.compile(
                r"(?<![0-9.,A-Za-z])(?<![0-9]-)(?<!\bper )" + body + r"(?![0-9A-Za-z])(?!-[0-9])", re.I)))
        else:
            v = re.escape(val)
            ctx = [rf"(answer|hash|value|correct)\W{{0,20}}{v}\b", rf"='{v}'",
                   rf'data-(?!level\b)[a-z-]+="{v}"']
            if len(val) >= 2:
                ctx.append(rf'(?<![\w"])"{v}"(?!\s*:)')
            for c in ctx:
                pats.append((f"L{level} answer context", re.compile(c, re.I)))
    return pats, lists


_B64_SCRIPT = re.compile(r"<script[^>]*>([A-Za-z0-9+/=\s]{16,})</script>", re.I)


def _decoded_blocks(text: str):
    """Decode base64 <script> payloads (quarto-live hides cell code this way)."""
    for m in _B64_SCRIPT.finditer(text):
        try:
            raw = base64.b64decode(re.sub(r"\s+", "", m.group(1)), validate=True)
            yield raw.decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue


def _skipped(path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(ROOT)
    except ValueError:
        return False
    return any(rel.parts[:len(s.parts)] == s.parts for s in SKIP_DIRS)


def _files(paths):
    for p in paths:
        p = Path(p)
        if not p.exists():
            continue
        if p.is_file():
            yield p
        else:
            for f in sorted(p.rglob("*")):
                if f.is_file():
                    yield f


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data-raw" / "answers.local.json"))
    ap.add_argument("paths", nargs="*", default=["game", "_site", "levels"])
    a = ap.parse_args()
    levels = json.loads(Path(a.answers).read_text(encoding="utf-8"))["levels"]
    pats, lists = _patterns(levels)
    hits = []
    for f in _files(a.paths):
        if fnmatch.fnmatch(f.name.lower(), "answers*.json"):
            hits.append((f, 0, "answers file present"))
            continue
        if _skipped(f):
            continue
        raw = f.read_bytes()
        if b"\x00" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        texts = [("", text)]
        if f.suffix.lower() in (".html", ".htm"):
            texts += [(" (decoded)", d) for d in _decoded_blocks(text)]
        for suffix, t in texts:
            for label, rx in pats:
                for m in rx.finditer(t):
                    hits.append((f, t.count("\n", 0, m.start()) + 1, label + suffix))
            for label, items in lists:
                for pos in _list_hits(t, items):
                    hits.append((f, t.count("\n", 0, pos) + 1, label + suffix))
    for f, line, label in hits:
        print(f"{f}:{line}: {label}")  # never print the matched text
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
