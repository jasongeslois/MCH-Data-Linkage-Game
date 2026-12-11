"""Level 2, played end to end against the rendered site in _site/.

Like the Level 1 tests, these download webR and its packages, so they need
network access. No answer value is written here: the top four facility IDs
are read from the learner's Step 2 output at runtime.
"""
import base64
import re
import subprocess
import sys
from pathlib import Path

import pytest

from progress_state import inject
from test_a11y_audit import axe_problems, open_page

ROOT = Path(__file__).resolve().parents[2]
LEVEL = "/levels/level-2.html"
WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000
GGPLOT_MS = 180_000       # the bonus cell downloads ggplot2 and its dependencies


def wait_for_webr(page, cell):
    """webR is ready once the cell's Run Code button is enabled."""
    page.locator(f"{cell} .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)


def run_cell(page, cell, expect, timeout=RUN_MS):
    """Click Run Code and wait until the cell's output contains `expect`."""
    page.locator(f"{cell} .exercise-editor-btn-run-code").click()
    out = page.locator(f"{cell} :is(.exercise-cell-output, .callout-important)", has_text=expect)
    out.first.wait_for(timeout=timeout)
    return out.first.inner_text()


def set_code(page, cell, code):
    """Replace a cell's code the way a learner would: select all, then type."""
    page.locator(f"{cell} .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)


def fill_step2(page, column):
    code = page.locator("#step2 .cm-content").inner_text()
    assert code.count("___") == 1, code
    set_code(page, "#step2", code.replace("___", column))
    page.locator("#step2 .exercise-editor-btn-run-code").click()


def top_four_from_output(page):
    """The four facility IDs at the top of the learner's sorted Step 2 count."""
    out = page.locator("#step2 .exercise-cell-output", has_text="facility_id").first.inner_text()
    rows = re.findall(r"^\s*\d+\s+(H\d\d)\s+(\d+)\s*$", out, re.M)
    assert len(rows) >= 5, out
    counts = [int(n) for _, n in rows]
    assert counts == sorted(counts, reverse=True), out
    # Four hospitals stand far above the rest
    assert counts[3] > 5 * counts[4], out
    return [fid for fid, _ in rows[:4]]


def solve_level2(page):
    """Run Step 2 correctly; return the top four IDs read from its output."""
    fill_step2(page, "facility_id")
    graded = page.locator("#step2 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()
    assert "top four" in graded.inner_text()
    return top_four_from_output(page)


def report(page, ids):
    # Lowercase, out of order, with spaces: the answer is normalized
    page.fill("#um-report-2", " , ".join(i.lower() for i in reversed(ids)))
    page.click("button:has-text('Report')")


def test_level2_flow(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")

    out = run_cell(page, "#step1", "2025")
    assert re.search(r"\b2024\b", out) and re.search(r"\b2025\b", out)

    ids = solve_level2(page)

    # Steps 3 and 4 run without hard-coded IDs
    months = run_cell(page, "#step3", "2025-01")
    assert "2025-12" in months
    joined = run_cell(page, "#step4", "facility_name")
    assert "bundle_participant" in joined and ids[0] in joined

    # Before the solve: no marks, no linkage column
    assert page.locator(".um-map .um-map-mark").count() == 0
    assert page.locator(".um-map .um-map-note").count() == 0
    assert "2025 linkage" not in page.locator(".um-map table").inner_text()

    report(page, ids)
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Leftover Hunter" in dialog.inner_text()
    dialog.locator("button").click()

    page.wait_for_timeout(500)
    marks = page.locator(".um-map .um-map-mark")
    assert marks.count() == 4
    assert sorted(marks.evaluate_all("ms => ms.map(m => m.dataset.site)")) == sorted(ids)
    assert page.locator('.um-note.is-struck[data-theory="bundle"]').count() == 1
    assert page.locator('.um-note.is-struck[data-theory="closure"]').count() == 1
    rows = {r.locator("td").first.inner_text(): r.locator("td.um-map-status").inner_text()
            for r in page.locator(".um-map table tbody tr").all()}
    assert all(rows[i] == "✗ Broken" for i in ids), rows
    assert rows["BC1"] == "— Not linked (no hospital stay)"
    assert sum(v == "✓ Linking" for v in rows.values()) == len(rows) - 5, rows
    assert "new AHDS platform" in page.locator(".um-map .um-map-note").inner_text()
    scene = page.locator('.um-on-solve[data-level="2"]')
    assert scene.is_visible()
    assert page.locator(".um-on-solve .um-next a").get_attribute("href") == "level-3.html"

    # The migration log is read at runtime, inside the scene
    wait_for_webr(page, "#migration")
    log = run_cell(page, "#migration", "Phase 1")
    assert all(i in log for i in ids), log

    page.reload()
    assert page.locator('.um-report[data-level="2"].is-solved').count() == 1
    assert page.locator(".um-map .um-map-mark").count() == 4
    assert page.locator('.um-note.is-struck[data-theory="bundle"]').count() == 1
    assert scene.is_visible()


def test_level2_wrong_column(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    scaffold = page.locator("#step2 .cm-content").inner_text()
    fill_step2(page, "county")
    msg = page.locator("#step2 .exercise-grade", has_text="by hospital")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0

    # The right column in quotes: a fixed string, not the column
    set_code(page, "#step2", scaffold.replace("___", '"facility_id"'))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade", has_text="Drop the quotes").wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0


def test_level2_no_ids_before_solve():
    """Ruling B: the built page carries no migration-log data before the solve."""
    html = (ROOT / "_site" / "levels" / "level-2.html").read_text(encoding="utf-8")
    # The log's status values and go-live date (quarto-live may also embed
    # cell code base64-encoded, so check the decoded scripts too)
    texts = [html]
    for blob in re.findall(r"<script[^>]*>([A-Za-z0-9+/=\s]{16,})</script>", html):
        try:
            texts.append(base64.b64decode(blob).decode("utf-8", "replace"))
        except ValueError:
            pass
    for text in texts:
        assert not re.search(r"\bLive\b", text)
        assert "Planned 2026" not in text
        assert "2025-01-06" not in text
    assert not re.search(r"H0\d\W{1,40}(Phase 1|2025-01-06|Live)", html)
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "check_no_plaintext.py"), "game", "levels", "_site"],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_level2_bonus_offline(context, site_url):
    context.route(re.compile(r"ggplot2"), lambda route: route.abort())
    page = context.new_page()
    page.set_default_timeout(4000)
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#bonus")
    out = run_cell(page, "#bonus", "couldn't download", timeout=GGPLOT_MS)
    assert "rest of the level works" in out
    assert page.locator("dialog.um-badge-dialog").count() == 0

    ids = solve_level2(page)
    report(page, ids)
    page.locator("dialog.um-badge-dialog").wait_for()
    assert "Leftover Hunter" in page.locator("dialog.um-badge-dialog").inner_text()


TARGETS_JS = """
() => {
  const a = document.activeElement;
  if (!a) return null;
  let kind = null;
  if (a.matches('.um-dialogue .um-btn')) kind = 'next';
  else if (a.matches('.callout-header[role=button]')) kind = 'hint:' + a.getAttribute('aria-label');
  else if (a.matches('#um-report-2')) kind = 'report';
  else if (a.matches('.um-bonus .exercise-editor-btn-run-code')) kind = 'bonus-run';
  if (!kind) return null;
  const all = Array.from(document.querySelectorAll('*'));
  return { kind, pos: all.indexOf(a), outline: getComputedStyle(a).outlineStyle };
}
"""


def test_level2_keyboard(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#bonus")
    page.locator(".um-report form").wait_for()

    seen = []
    for _ in range(400):
        page.keyboard.press("Tab")
        hit = page.evaluate(TARGETS_JS)
        if hit and (not seen or seen[-1]["pos"] != hit["pos"]):
            seen.append(hit)
        if hit and hit["kind"] == "bonus-run":
            break

    kinds = [h["kind"] for h in seen]
    assert "next" in kinds
    assert sum(k.startswith("hint:") for k in kinds) == 3, kinds
    assert "report" in kinds
    assert kinds[-1] == "bonus-run", kinds
    positions = [h["pos"] for h in seen]
    assert positions == sorted(positions), kinds          # DOM order
    for h in seen:
        assert h["outline"] != "none", h
    assert page.locator(".exercise-solution:not(.d-none)").count() == 0


def test_level2_bonus_plot_awards_badge(page, site_url):
    """Online: the bonus cell installs ggplot2, draws the chart and awards Plot Twist."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#bonus")
    page.locator("#bonus .exercise-editor-btn-run-code").click()
    graded = page.locator("#bonus .exercise-grade.alert-success")
    graded.wait_for(timeout=GGPLOT_MS)
    assert "Plot twist" in graded.inner_text()
    assert page.locator("#bonus :is(img, canvas)").count() >= 1
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Plot Twist" in dialog.inner_text()


def test_level2_unmatched_label():
    """The unmatched pile is about the join, not the mothers: their stays
    exist, the join just didn't find them."""
    html = (ROOT / "_site" / "levels" / "level-2.html").read_text(encoding="utf-8")
    pile = re.search(r'um-stack-unmatched.*?</div>', html, re.S).group(0)
    assert "hospital stay wasn" in pile        # "wasn't", curled or not
    assert "Births with no hospital stay" not in html


# ------------------------------------------ story, steps and report clarity ----
# Page text only. No answer value is written here: the top four IDs are read
# from the Step 2 output at runtime.
QUESTION = "Which theory do the hospitals at the top of the Step 4 table support?"
HINT_BUNDLE = ("Look at the bundle_participant column in the top rows. If the bundle "
               "explained the drop, those would be bundle hospitals, and they aren\u2019t.")
REPLY = ("Right. The bundle hospitals aren\u2019t at the top, and a closure in March can\u2019t "
         "explain a jump that began in January. Whatever these hospitals share isn\u2019t in "
         "this table. It may be in how their records reach the bureau.")
WHERE = ("Where to look: Run the Solution in Step 2. The answer is the four facility_id "
         "values at the top of the table, where n is far larger than in the other rows.")
HOSPITAL = re.compile(r"\bH\d\d\b")
# The verbs whose first use on the page must carry a plain comment, and the
# text that comment starts with
VERBS = {"load_case_file": "load_case_file():", "glimpse": "glimpse():", "head": "head():",
         "|>": "|>", "filter": "filter():", "%in%": "%in%", "mutate": "mutate():",
         "substr": "substr()", "as.integer": "as.integer()", "anti_join": "anti_join():",
         "count": "count():", "slice_head": "slice_head():", "as.Date": "as.Date()",
         "format": "format()", "print": "print()", "left_join": "left_join():",
         "select": "select():", "tryCatch": "tryCatch()", "library": "library()",
         "stop": "stop()", "paste0": "paste0()", "group_by": "group_by():",
         "summarise": "summarise():", "mean": "mean()", "c": "c():"}
# Cells a player sees, in page order (the migration log is inside the hidden scene)
VISIBLE_CODE_JS = """() => Array.from(document.querySelectorAll(
  '#look .cm-content, #step1 .cm-content, #step2 .cm-content, #step3 .cm-content, ' +
  '#step4 .cm-content, #bonus .cm-content, .solution pre, .callout-tip pre'))
  .map(n => n.innerText)"""


def _code_and_comment(line):
    code, _, comment = line.partition("#")
    return code, comment


def open_question(page):
    """Step Linda's question dialogue to its question panel; return it."""
    box = page.locator(".um-dialogue:has(.um-ask-choices)")
    assert box.count() == 1
    nxt = box.locator(".um-dialogue-nav button")
    for _ in range(6):
        if box.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    return box


def test_level2_sofar(page, site_url):
    page.goto(site_url + LEVEL)
    box = page.locator(".um-sofar")
    assert box.count() == 1
    assert page.evaluate("document.querySelector('.um-banner').nextElementSibling.matches('.um-sofar')")
    text = " ".join(box.inner_text().split()).replace("’", "'")
    for part in ("The story so far:", "What you're looking for now:", "New terms:",
                 "anti_join()", "unmatched", "SMM rate"):
        assert part in text, (part, text)
    # No hospital ID, no figure (only the years)
    assert not HOSPITAL.search(text), text
    assert not re.search(r"\d", re.sub(r"\b20(24|25)\b", "", text)), text


def test_level2_standalone(page, site_url):
    """A fresh browser opens Level 2 directly: nothing earlier is needed."""
    page.goto(site_url + LEVEL)
    assert page.locator(".um-sofar").is_visible()
    hud = page.locator(".um-hud")
    assert "Level 2/" in hud.inner_text()
    assert hud.locator(".um-pip.is-on").count() == 0
    wait_for_webr(page, "#step1")
    out = run_cell(page, "#step1", "2025")
    assert re.search(r"\b2024\b", out)


def test_level2_look_cell_shows_blank_columns(page, site_url):
    page.goto(site_url + LEVEL)
    look = page.locator("#look")
    assert look.count() == 1
    assert look.locator(".exercise-grade, .exercise-editor-btn-solution").count() == 0
    assert page.evaluate("""() => !!(document.querySelector('#look')
      .compareDocumentPosition(document.querySelector('#step1')) & Node.DOCUMENT_POSITION_FOLLOWING)""")
    wait_for_webr(page, "#look")
    caption = look.locator(".card-header, .exercise-cell-caption, .card-title").first.inner_text()
    assert caption.strip().startswith("Look at the data:"), caption
    code = look.locator(".cm-content").inner_text()
    for call in ("glimpse(births)", "glimpse(stays)", "head(facilities)"):
        assert call in code, code
    # Nothing here counts or splits off the unmatched births
    calls = "\n".join(_code_and_comment(ln)[0] for ln in code.splitlines())
    assert "count(" not in calls and "anti_join(" not in calls, calls
    out = run_cell(page, "#look", "facility_name")
    for col in ("facility_id", "birth_id", "stay_id", "bundle_participant"):
        assert col in out, col
    assert not re.search(r"(?m)^\$ n\b", out), out       # no count column
    note = " ".join(look.locator("p").last.inner_text().split())
    assert "facility_id" in note, note


def test_level2_comments_keep_checks(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#bonus")
    cells = page.evaluate(VISIBLE_CODE_JS)
    for verb, label in VERBS.items():
        pat = re.compile(re.escape(verb) if verb in ("|>", "%in%")
                         else r"(?<![\w.:])" + re.escape(verb) + r"\(")
        found = False
        for cell in cells:
            lines = cell.splitlines()
            uses = [i for i, ln in enumerate(lines) if pat.search(_code_and_comment(ln)[0])]
            if not uses:
                continue
            notes = [i for i, ln in enumerate(lines) if label in _code_and_comment(ln)[1]]
            assert notes and notes[0] <= uses[0], (verb, cell)
            found = True
            break
        assert found, verb
    # Step 2's comments never name the blank's column
    code = page.locator("#step2 .cm-content").inner_text()
    comments = [_code_and_comment(ln)[1] for ln in code.splitlines() if "#" in ln]
    assert comments and not any("facility" in c for c in comments), comments
    # The commented scaffold still grades: a wrong fill not, the right one correct
    fill_step2(page, "county")
    page.locator("#step2 .exercise-grade", has_text="by hospital").wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0
    set_code(page, "#step2", code)          # back to the commented scaffold
    solve_level2(page)


def test_level2_code_fits_presenter_editor(page, site_url):
    """Comments keep the lines short: no editor scrolls sideways at 1280 px
    in Presenter view."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#bonus")
    widths = page.evaluate("""Array.from(document.querySelectorAll('.cm-scroller'))
      .filter(n => n.getClientRects().length)
      .map(n => [n.closest('[id]') && n.closest('[id]').id, n.scrollWidth, n.clientWidth])""")
    assert len(widths) >= 6
    for cell, sw, cw in widths:
        assert sw <= cw, (cell, sw, cw)


def test_level2_report_explains_itself(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator(".um-report form").wait_for()
    # Prose paragraphs between the Step 2 heading and the report box
    paras = page.evaluate("""() => {
      const h = Array.from(document.querySelectorAll('main h2')).find(n => n.textContent.includes('Step 2'));
      const report = document.querySelector('.um-report');
      return Array.from(document.querySelectorAll('main p')).filter(p =>
        (h.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) &&
        (report.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_PRECEDING) &&
        !p.closest('.um-report, .callout, .cell, .exercise-cell, pre, .um-dialogue'))
        .map(p => p.textContent.replace(/\\s+/g, ' ').trim());
    }""")
    assert any("Step 2" in p and "facility_id" in p for p in paras), paras
    assert any(re.search(r"An unmatched birth is [^.]+\.", p) for p in paras), paras
    assert any("top of that table" in p and "far above the rest" in p for p in paras), paras
    label = " ".join(page.locator("label.um-report-label").inner_text().split())
    above = paras[-1]
    for part in ("any order", "upper or lower case"):
        assert part in label or part in above, (part, label, above)


def test_level2_partial_feedback_live(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    ids = solve_level2(page)
    page.fill("#um-report-2", ids[0])
    page.click("button:has-text('Report')")
    page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")
    assert page.locator(".um-report .um-feedback").inner_text() == \
        "1 of your 1 is right. The answer has 4 in all."
    assert page.locator(".um-report.is-solved").count() == 0


def test_level2_where_and_skip(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    ids = solve_level2(page)
    out = page.locator("#step2 .exercise-cell-output", has_text="facility_id").first.inner_text()
    others = [f for f in re.findall(r"^\s*\d+\s+(H\d\d)\s+\d+\s*$", out, re.M) if f not in ids]
    assert len(others) >= 3, out
    where = page.locator(".um-report .um-where")
    assert where.count() == 1 and where.is_hidden()

    def submit(value):
        page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
        page.fill("#um-report-2", value)
        page.locator("#um-report-2").press("Enter")
        page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")

    submit(others[0])
    assert where.is_hidden()
    submit(others[1])
    assert where.is_visible()
    assert " ".join(where.inner_text().split()) == WHERE
    assert page.locator(".um-skip").count() == 0
    submit(others[2])
    page.locator(".um-skip").click()
    scene = page.locator('.um-on-solve[data-level="2"]')
    assert scene.is_visible()
    answers = page.locator('.um-answer[data-level="2"], .um-on-solve[data-level="2"] .um-answer')
    assert answers.count() >= 1
    for a in answers.all():
        assert a.inner_text() == "(skipped)"
    assert page.locator(".um-map .um-map-mark").count() == 0
    assert "2025 linkage" not in page.locator(".um-map table").inner_text()
    body = page.locator("body").inner_text()
    for sep in (",", ", "):
        assert sep.join(sorted(ids)) not in body
    for part in (scene, page.locator(".um-board"), page.locator(".um-hud")):
        assert not any(i in part.inner_text() for i in ids), part
    assert page.locator(".um-report.is-solved").count() == 0


def test_level2_skipped_copy(page, site_url):
    inject(page, [], skipped=(2,))
    page.goto(site_url + LEVEL)
    scene = page.locator('.um-on-solve[data-level="2"]')
    scene.wait_for()
    jessica = scene.locator('.um-dialogue[data-speaker="jessica"] .um-dialogue-text p').first
    line = jessica.inner_text()
    assert "(skipped)" in line and "?" not in line, line
    assert page.locator(".um-map .um-map-mark").count() == 0
    assert "2025 linkage" not in page.locator(".um-map table").inner_text()
    # "I know those four" is not glued to the answer span
    html = (ROOT / "_site" / "levels" / "level-2.html").read_text(encoding="utf-8")
    assert "I know those four" in html
    assert not re.search(r"um-answer[^>]*>[^<]*</span>\W{0,4}I know those four", html)


def test_level2_question_after_map(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator(".um-ask-choices").wait_for(state="attached")
    order = page.evaluate("""() => {
      const q = document.querySelector('.um-ask-choices').closest('.um-dialogue');
      const after = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
      return [after(document.querySelector('.um-map'), q), after(q, document.querySelector('.um-report'))];
    }""")
    assert order == [True, True]


def test_level2_question(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator(".um-ask-choices").wait_for(state="attached")
    box = open_question(page)
    assert box.get_attribute("data-speaker") == "linda"
    labelled = box.locator(".um-ask-choices").get_attribute("aria-labelledby")
    assert page.locator(f"#{labelled}").text_content().strip() == QUESTION
    choices = box.locator("button.um-ask-opt")
    assert choices.count() == 3
    choices.nth(0).click()
    assert box.locator("p.um-ask-hint").inner_text() == HINT_BUNDLE
    assert choices.nth(0).is_disabled()
    choices.nth(2).click()
    assert "is-right" in choices.nth(2).get_attribute("class")
    assert box.locator("p.um-ask-reply").inner_text() == REPLY
    assert page.locator(".um-report.is-solved").count() == 0


def test_level2_page_text_names_no_answer():
    """The story box, question, hints, replies and where-to-look line name no
    hospital ID, and the question names no other attribute of the top
    hospitals (region or level of care), so nothing narrows the answer. The
    look cell's output is checked in test_level2_look_cell_shows_blank_columns."""
    html = (ROOT / "_site" / "levels" / "level-2.html").read_text(encoding="utf-8")
    # The question block, attributes included (its hints and reply live there)
    ask = re.search(r'<div class="um-ask".*?</div>', html, re.S).group(0)
    regions = {r.strip('"') for r in re.findall(
        r'^"H\d\d","[^"]*","([^"]*)"', (ROOT / "data" / "facilities.csv").read_text(), re.M)}
    assert len(regions) >= 5, regions
    for word in sorted(regions) + ["region", "level of care", "levels of care", "Level I"]:
        assert word.lower() not in ask.lower(), word
    for attr_name in ("data-hint", "data-reply"):
        vals = re.findall(attr_name + r'="([^"]*)"', html)
        assert vals, attr_name
        for v in vals:
            assert not HOSPITAL.search(v), v
    for cls in ("um-sofar", "um-ask", "um-where"):
        m = re.search(r'<div class="' + cls + r'"[^>]*>(.*?)</div>', html, re.S)
        assert m, cls
        assert not HOSPITAL.search(re.sub(r"<[^>]+>", "", m.group(1))), cls
    hints = re.findall(r"Hint \d.*?</div>\s*</div>\s*</div>", html, re.S)
    assert len(hints) == 3
    for h in hints:
        assert not HOSPITAL.search(re.sub(r"<[^>]+>", "", h)), h
    # Hint 3 mirrors the Step 2 scaffold, blank kept
    hint3 = re.sub(r"<[^>]+>", "", hints[2]).replace("&gt;", ">")
    assert "filter(year == 2025)" in hint3 and "count(___, sort = TRUE)" in hint3, hint3
    # A real fall in SMM is not claimed to show up everywhere
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
    for phrase in ("fall everywhere", "show up across many hospitals"):
        assert phrase not in text, phrase
    assert "wouldn’t stop births from finding their hospital stays" in text.replace("'", "’")


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_level2_axe_question_and_skip(page, site_url, scheme):
    """Level 2 with its question answered and its report skipped: the reply,
    the where-to-look line and the skipped scene pass axe."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [], skipped=(2,), asked=("l2-what-in-common",))
    open_page(page, site_url + LEVEL)
    assert page.locator(".um-ask-reply").count() == 1
    assert page.locator('.um-on-solve[data-level="2"]').is_visible()
    assert page.locator(".um-report .um-where").is_visible()
    assert axe_problems(page) == []
