import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from answers_lib import hash_answer, hash_item, normalize_answer  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "answer_vectors.json").read_text(encoding="utf-8"))
NORM = [v for v in VECTORS if "mode" in v]
HASH = [v for v in VECTORS if "salt" in v and "normalized" in v]
ITEM = [v for v in VECTORS if "item" in v]


def test_normalize_vectors():
    for v in NORM:
        assert normalize_answer(v["raw"], v["mode"], v.get("decimals")) == v["normalized"], v


def test_hash_vectors():
    for v in HASH:
        assert hash_answer(v["salt"], v["normalized"]) == v["hash"], v


def test_item_hash_vectors():
    assert ITEM
    for v in ITEM:
        assert hash_item(v["salt"], v["item"]) == v["hash"], v
        assert v["hash"] == hash_answer(v["salt"], "item:" + v["item"])


def test_bad_decimals_rejected():
    import pytest
    for d in (-1, 1.5, "2", True):
        with pytest.raises(ValueError):
            normalize_answer("4", "number", d)


def test_decimals_ignored_for_text_and_list():
    assert normalize_answer(" A.55 ", "text", 0) == "a.55"
    assert normalize_answer("b,a", "sorted-list", 0) == "A,B"


def test_vectors_do_not_contain_real_answers():
    """Vectors use made-up values only. Compared in code; nothing is printed."""
    import pytest
    local = ROOT / "data-raw" / "answers.local.json"
    if not local.exists():
        pytest.skip("answers.local.json not present")
    levels = json.loads(local.read_text(encoding="utf-8"))["levels"]
    secret = set()
    for spec in levels.values():
        for value in [spec["answer"]] + [w["value"] for w in spec.get("wrong", [])]:
            for mode in ("text", "number", "percent", "sorted-list"):
                for dec in (None, 0):
                    secret.add(normalize_answer(value, mode, dec))
    secret.discard("")
    found = 0
    for v in VECTORS:
        for key in ("raw", "normalized"):
            if key in v:
                for mode in ("text", "number", "percent", "sorted-list"):
                    for dec in (None, 0):   # also catch values that round to one
                        if normalize_answer(v[key], mode, dec) in secret:
                            found += 1
    assert found == 0, f"{found} vector field(s) match a real answer or listed wrong value"
