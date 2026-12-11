"""Checks on the level sources themselves (no rendering needed)."""
import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted((ROOT / "levels").glob("level-*.qmd")) + [ROOT / "ending.qmd"]
C_COMMENT = "c(): combine values into one set"


def test_pages_found():
    assert len(PAGES) == 6


def test_question_ids_unique_across_game():
    """Answered questions are saved by data-id for the whole game, so an id
    used on two pages would mark both answered."""
    ids = []
    for page in PAGES:
        ids += re.findall(r'\.um-ask\b[^}]*\bdata-id="([^"]+)"', page.read_text(encoding="utf-8"))
    assert len(ids) == 5, ids
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    assert dupes == [], dupes


def test_c_comment_wording():
    """In R a list is its own type, so c() is never "a list of values"."""
    for n in (2, 4, 5):
        text = (ROOT / "levels" / f"level-{n}.qmd").read_text(encoding="utf-8")
        assert C_COMMENT in text, n
        assert "list of values" not in text, n


# ---------------------------------------------------------------------------
# Births bar sketch (.um-flow): a labeled sketch that must not give away a
# match rate. The real shares are computed from the case files here, at test
# time, and never written down.
# ---------------------------------------------------------------------------

FLOW_RE = re.compile(r"^::: \{\.um-flow ([^\n]*)\}\n(.*?)^:::$", re.S | re.M)
BAR_RE = re.compile(r'\[([^\]]+)\]\{\.um-flow-bar data-smm="(\d+)" data-lost="(\d+)"\}')
CLEAR_MARGIN = 5      # percentage points between a sketch width and the real share


DIV_OPEN = re.compile(r"^:{3,}\s*\S")     # ::: {.class} or ::: name
DIV_CLOSE = re.compile(r"^:{3,}\s*$")
FENCE_LINE = re.compile(r"^\s*`{3,}")
POINT = {1: "**The point:** The births in the striped part weren't linked. The mothers didn't get healthier:",
         5: "is now counted, and the 2025 rate comes out close to 2024's."}


def div_spans(text):
    """(opening line, closing line, opening line's text) for every Pandoc
    fenced div, by nesting. Lines inside code fences are skipped."""
    spans, stack, in_code = [], [], False
    for i, line in enumerate(text.split("\n")):
        if FENCE_LINE.match(line):
            in_code = not in_code
        elif in_code:
            continue
        elif DIV_CLOSE.match(line):
            assert stack, f"line {i + 1}: a div closes that never opened"
            start, head = stack.pop()
            spans.append((start, i, head))
        elif DIV_OPEN.match(line):
            stack.append((i, line))
    assert not stack, f"line {stack[-1][0] + 1}: a div never closes"
    return spans


def test_div_spans_follow_nesting():
    text = "::: {.a}\n:::: {.b}\ntext\n::::\n```r\n::: {.not-a-div}\n```\n:::\n::: {.c}\n:::"
    assert div_spans(text) == [(1, 3, ":::: {.b}"), (0, 7, "::: {.a}"), (8, 9, "::: {.c}")]


def flow_blocks(level):
    text = (ROOT / "levels" / f"level-{level}.qmd").read_text(encoding="utf-8")
    return FLOW_RE.findall(text)


def flow_bars(level):
    (_, body), = flow_blocks(level)
    return [(label, int(smm), int(lost)) for label, smm, lost in BAR_RE.findall(body)]


@pytest.mark.parametrize("level,labels", [(1, ["2024", "2025"]),
                                          (5, ["2024", "2025 draft", "2025 repaired"])])
def test_flow_sketch_is_labeled_and_prints_no_figures(level, labels):
    blocks = flow_blocks(level)
    assert len(blocks) == 1, level
    attrs, body = blocks[0]
    caption = re.search(r'data-caption="([^"]*)"', attrs).group(1)
    assert "Sketch, not to scale" in caption
    assert [b[0] for b in flow_bars(level)] == labels
    assert "**The point:**" in body
    # No percentage is printed anywhere in the picture, in either spelling,
    # and the only numbers in its text are the years.
    assert "%" not in attrs + body
    assert "percent" not in (attrs + body).lower()
    prose = BAR_RE.sub("", body)
    assert set(re.findall(r"\d+(?:\.\d+)?", prose + caption)) <= {"2024", "2025"}, prose
    # It sits inside the level's on-solve block (nested in it, not merely
    # after its opening line), so it shows only after a solve or a skip
    text = (ROOT / "levels" / f"level-{level}.qmd").read_text(encoding="utf-8")
    spans = div_spans(text)
    (solve_open, solve_close), = [(a, b) for a, b, head in spans
                                  if f'.um-on-solve data-level="{level}"' in head]
    (flow_open, flow_close), = [(a, b) for a, b, head in spans if "{.um-flow " in head]
    assert solve_open < flow_open and flow_close < solve_close
    # The point sentence says what the stripes are, in plain words
    assert POINT[level] in " ".join(body.split())


def _rows(name):
    with open(ROOT / "data" / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _iso_dob(text):
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", text)
    return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else text


def _full_mrn(mrn):
    m = re.fullmatch(r"(H\d{2})-(\d+)", mrn)
    return f"MRN-{m.group(1)}-{int(m.group(2)):06d}" if m else mrn


def real_shares():
    """{bar label: (percent of hospital births with SMM found, percent not
    linked)}: the draft join on the keys as stored, and the repaired join."""
    births = [b for b in _rows("births.csv") if b["facility_id"] not in ("BC1", "HOME")]
    stays = _rows("discharges.csv")
    raw, fixed = {}, {}
    for s in stays:
        flag = int(s["smm_flag"] or 0)
        k = (s["facility_id"], s["mrn"], s["mother_dob"])
        raw[k] = max(raw.get(k, 0), flag)
        if s["stay_type"] == "delivery":
            k = (s["facility_id"], _full_mrn(s["mrn"]), _iso_dob(s["mother_dob"]))
            fixed[k] = max(fixed.get(k, 0), flag)

    def shares(year, found):
        mine = [(b["facility_id"], b["mother_mrn"], b["mother_dob"]) for b in births
                if b["birth_date"].startswith(year)]
        smm = sum(found.get(k, 0) for k in mine)
        lost = sum(1 for k in mine if k not in found)
        return 100 * smm / len(mine), 100 * lost / len(mine)

    return {"2024": shares("2024", raw), "2025": shares("2025", raw),
            "2025 draft": shares("2025", raw), "2025 repaired": shares("2025", fixed)}


@pytest.mark.parametrize("level", [1, 5])
def test_flow_sketch_widths_encode_no_answer(level):
    """Each drawn width is a round number that is clearly off the real share,
    so the picture cannot be read as a match rate (or its complement) or as
    an SMM rate. Every comparison with the data is reduced to True or False
    before it is asserted, so a failure names the bar and never prints a
    value worked out from the case files."""
    real = real_shares()
    bars = flow_bars(level)
    assert bars
    for label, smm, lost in bars:
        real_smm, real_lost = real[label]
        assert 0 < smm < 100 and 0 < lost < 100 and smm + lost < 100, label
        # The not-linked width is the complement of the match rate (a report
        # answer), so this one check also keeps the linked width off it.
        lost_too_close = abs(lost - real_lost) < CLEAR_MARGIN
        assert not lost_too_close, f"{label}: not-linked width too close to the data"
        # The amber segment is not drawn to scale. This guards against a
        # later edit that redraws it to scale, which would show the SMM rate
        # as a width.
        smm_too_close = abs(smm - real_smm) < CLEAR_MARGIN
        assert not smm_too_close, f"{label}: SMM width too close to the data"
        ok_too_close = abs((100 - smm - lost) - (100 - real_lost - real_smm)) < CLEAR_MARGIN
        assert not ok_too_close, f"{label}: linked-no-SMM width too close to the data"


def test_flow_sketch_relations_hold_in_the_data():
    """The sketch and its sentences claim only an ordering: the draft 2025
    join loses far more births and finds less SMM than 2024, and the repaired
    2025 join is close to 2024 on both. Check each against the case files
    (as True or False, so a failure prints no value from the data)."""
    real = real_shares()
    smm24, lost24 = real["2024"]
    smm_d, lost_d = real["2025 draft"]
    smm_r, lost_r = real["2025 repaired"]
    draft_loses_far_more = lost_d > 3 * lost24
    assert draft_loses_far_more, "2025 draft: not far more births unlinked than 2024"
    draft_finds_less_smm = smm_d < smm24
    assert draft_finds_less_smm, "2025 draft: SMM found is not below 2024"
    repaired_links_like_2024 = abs(lost_r - lost24) < 2              # percentage points
    assert repaired_links_like_2024, "2025 repaired: not-linked share is not close to 2024"
    repaired_smm_like_2024 = abs(smm_r - smm24) / smm24 < 0.1        # "close to 2024's"
    assert repaired_smm_like_2024, "2025 repaired: SMM found is not close to 2024"
    bars = dict((label, (smm, lost)) for label, smm, lost in flow_bars(5))
    assert bars["2025 repaired"] == bars["2024"]
    assert bars["2025 draft"][0] < bars["2024"][0] and bars["2025 draft"][1] > bars["2024"][1]


def test_fanout_example_is_in_the_case_files():
    """Level 4's one-birth-two-stays picture shows a real pair from the data."""
    text = (ROOT / "levels" / "level-4.qmd").read_text(encoding="utf-8")
    block = re.search(r"^::: \{\.um-fanout [^\n]*\}\n(.*?)^::: \{\.um-fanout-fixed\}", text, re.S | re.M).group(1)
    fac, mrn, born = re.search(r"\| (H\d{2}) · (MRN-H\d{2}-\d{6}) · birth on (\d{4}-\d{2}-\d{2}) \|", block).groups()
    admitted = dict(re.findall(r"\| (Delivery|Antepartum) stay, admitted (\d{4}-\d{2}-\d{2}) \|", block))
    assert set(admitted) == {"Delivery", "Antepartum"}
    birth, = [b for b in _rows("births.csv") if b["facility_id"] == fac and b["mother_mrn"] == mrn]
    assert birth["birth_date"] == born
    mine = {s["stay_type"]: s["admit_date"] for s in _rows("discharges.csv")
            if s["facility_id"] == fac and _full_mrn(s["mrn"]) == mrn
            and _iso_dob(s["mother_dob"]) == birth["mother_dob"]}
    assert mine == {"delivery": admitted["Delivery"], "antepartum": admitted["Antepartum"]}
