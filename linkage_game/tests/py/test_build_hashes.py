import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from answers_lib import hash_answer, hash_item  # noqa: E402

PY = sys.executable


def _answers(tmp_path, wrong_value="40", decimals=None):
    p = tmp_path / "answers.json"
    spec = {"mode": "percent", "answer": "42",
            "wrong": [{"value": wrong_value, "message": "Not quite."}]}
    if decimals is not None:
        spec["decimals"] = decimals
    p.write_text(json.dumps({"levels": {"1": spec}}), encoding="utf-8")
    return p


def _build(tmp_path, **kw):
    out = tmp_path / "answers.js"
    r = subprocess.run([PY, str(ROOT / "tools" / "build_hashes.py"),
                        "--answers", str(_answers(tmp_path, **kw)), "--out", str(out)],
                       capture_output=True, text=True)
    return r, out


def test_build_output(tmp_path):
    r, out = _build(tmp_path)
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    prefix = "window.UM_ANSWERS = "
    assert text.startswith(prefix)
    data = json.loads(text[len(prefix):].strip().rstrip(";"))
    e = data["1"]
    assert e["salt"] == "unmatched-L1:" and e["mode"] == "percent"
    assert e["hash"] == hash_answer("unmatched-L1:", "42")
    assert e["wrong"] == {hash_answer("unmatched-L1:", "40"): "Not quite."}
    assert '"42"' not in text and "answer" not in text.lower().replace("window.um_answers", "")
    assert "decimals" not in e


def _load(out):
    text = out.read_text(encoding="utf-8")
    return json.loads(text[len("window.UM_ANSWERS = "):].strip().rstrip(";"))


def test_build_emits_decimals_and_rounds_wrong(tmp_path):
    r, out = _build(tmp_path, wrong_value="0.4043", decimals=0)
    assert r.returncode == 0, r.stderr
    e = _load(out)["1"]
    assert e["decimals"] == 0
    assert e["hash"] == hash_answer("unmatched-L1:", "42")
    assert e["wrong"] == {hash_answer("unmatched-L1:", "40"): "Not quite."}


def test_wrong_rounding_to_answer_fails(tmp_path):
    r, _ = _build(tmp_path, wrong_value="41.6", decimals=0)
    assert r.returncode != 0


def test_bad_decimals_fails(tmp_path):
    for n, d in enumerate((-1, 1.5, "0", True)):
        sub = tmp_path / str(n)
        sub.mkdir()
        r, _ = _build(sub, decimals=d)
        assert r.returncode != 0, d


def test_wrong_equal_to_answer_fails(tmp_path):
    r, _ = _build(tmp_path, wrong_value="42.0")
    assert r.returncode != 0


def test_sorted_list_level_gains_item_hashes(tmp_path):
    p = tmp_path / "answers.json"
    p.write_text(json.dumps({"levels": {
        "1": {"mode": "number", "answer": "42"},
        "2": {"mode": "sorted-list", "answer": "H03, h01"}}}), encoding="utf-8")
    out = tmp_path / "answers.js"
    r = subprocess.run([PY, str(ROOT / "tools" / "build_hashes.py"), "--answers", str(p), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    data = _load(out)
    salt = "unmatched-L2:"
    assert data["2"]["items"] == sorted([hash_item(salt, "H01"), hash_item(salt, "H03")])
    assert data["2"]["hash"] == hash_answer(salt, "H01,H03")
    assert "items" not in data["1"]


def _check(tmp_path, content):
    f = tmp_path / "page.html"
    f.write_text(content, encoding="utf-8")
    return subprocess.run([PY, str(ROOT / "tools" / "check_no_plaintext.py"),
                           "--answers", str(_answers(tmp_path)), str(f)],
                          capture_output=True, text=True)


def test_check_flags_answer_attribute(tmp_path):
    assert _check(tmp_path, '<div data-hash="42"></div>').returncode == 1


def test_check_passes_hash_only(tmp_path):
    h = hash_answer("unmatched-L1:", "42")
    assert _check(tmp_path, f'<div data-hash="{h}">There were 42 days.</div>').returncode == 0


def test_check_flags_answers_file(tmp_path):
    d = tmp_path / "scan"
    d.mkdir()
    (d / "answers.local.json").write_text("{}", encoding="utf-8")
    r = subprocess.run([PY, str(ROOT / "tools" / "check_no_plaintext.py"),
                        "--answers", str(_answers(tmp_path)), str(d)],
                       capture_output=True, text=True)
    assert r.returncode == 1


# ---- fix round 1 ----
def _scan(tmp_path, content, name="page.html", answer="42", mode="number"):
    tmp_path.mkdir(exist_ok=True)
    a = tmp_path / "a.json"
    a.write_text(json.dumps({"levels": {"1": {"mode": mode, "answer": answer}}}), encoding="utf-8")
    d = tmp_path / "scan"
    d.mkdir(exist_ok=True)
    (d / name).write_text(content, encoding="utf-8")
    return subprocess.run([PY, str(ROOT / "tools" / "check_no_plaintext.py"),
                           "--answers", str(a), str(d)], capture_output=True, text=True).returncode


def test_base64_script_decoded(tmp_path):
    import base64
    b = base64.b64encode(b'{"setup": "x", "answer": 42}').decode()
    assert _scan(tmp_path, f'<script type="application/json">{b}</script>') == 1
    ok = base64.b64encode(b'{"setup": "x"}').decode()
    assert _scan(tmp_path, f'<script type="application/json">{ok}</script>') == 0


LIST = "X01,X02,X03,X04"


def _list(tmp_path, content):
    return _scan(tmp_path, content, answer=LIST, mode="sorted-list")


def test_list_forms(tmp_path):
    assert _list(tmp_path, 'ids <- c("X02","X01", "X04","X03")') == 1
    assert _list(tmp_path, "X01, X02, X03 and X04") == 1
    assert _list(tmp_path, "<code>X01</code>, <code>X02</code>, <code>X03</code>, <code>X04</code>") == 1
    assert _list(tmp_path, "[X04 | X03 / X02 | X01]") == 1
    assert _list(tmp_path, "X01, X02, X03") == 0
    assert _list(tmp_path, "X01 is here. " + "filler words " * 20 + "X02 X03 X04") == 0


def test_small_number_context(tmp_path):
    kw = dict(answer="3", mode="number")
    assert _scan(tmp_path, '<div data-level="3">', **kw) == 0
    assert _scan(tmp_path, '{"3": {', **kw) == 0
    assert _scan(tmp_path, '<div data-answer="3">', **kw) == 1


def test_count_context(tmp_path):
    kw = dict(answer="1234", mode="number")
    assert _scan(tmp_path, "rate per 1,234", **kw) == 0
    assert _scan(tmp_path, "on 1234-05-06", **kw) == 0
    assert _scan(tmp_path, "count is 1,234", **kw) == 1


def test_answers_json_names(tmp_path):
    assert _scan(tmp_path, "{}", name="answers.v2.json") == 1
    assert _scan(tmp_path / "b", "{}", name="answers.js") == 0


# ---- fix round 2 ----
def test_list_complete_window_before_trim(tmp_path):
    assert _list(tmp_path, "X01 X02 X03 X04" + " X01" * 40) == 1


def test_per_word_boundary(tmp_path):
    kw = dict(answer="1234", mode="number")
    assert _scan(tmp_path, "super 1,234", **kw) == 1
    assert _scan(tmp_path / "b", "per 1,234", **kw) == 0


def test_short_base64_script(tmp_path):
    import base64
    b = base64.b64encode(b'{"answer":42}').decode()
    assert _scan(tmp_path, f"<script>{b}</script>") == 1


def test_shipped_answers_keep_rounding_rule():
    """The rounding rule must survive a data rebuild (make_data.R, then
    build_hashes.py): every numeric level rounds to a whole number."""
    js = (ROOT / "game" / "answers.js").read_text(encoding="utf-8")
    body = js[js.index("{"):js.rindex("}") + 1]
    levels = json.loads(body)
    for level in ("1", "3", "4", "5"):
        assert levels[level].get("decimals") == 0, f"level {level} lost decimals"
    assert "decimals" not in levels["2"]
