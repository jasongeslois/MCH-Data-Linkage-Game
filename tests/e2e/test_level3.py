"""Level 3, played end to end against the rendered site in _site/.

Like the Level 1 and 2 tests, these download webR and its packages, so they
need network access. No answer value is written here: the count of MM/DD/YYYY
birth dates is read from the learner's Step 2 output at runtime.
"""
import re
from pathlib import Path

import pytest

from progress_state import inject
from test_a11y_audit import axe_problems, open_page

ROOT = Path(__file__).resolve().parents[2]
LEVEL = "/levels/level-3.html"
WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000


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


def count_from_output(page):
    """The single count in the learner's Step 2 summary."""
    out = page.locator("#step2 .exercise-cell-output", has_text="n_mmdd").first.inner_text()
    rows = re.findall(r"^\s*1\s+(\d+)\s*$", out, re.M)
    assert len(rows) == 1, out
    return int(rows[0])


def test_level3_flow(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")

    # The record viewer shows the showcase pair, mismatched AHDS fields boxed
    viewer = page.locator(".um-viewer")
    assert "MRN-H05-001234" in viewer.inner_text()
    assert page.locator(".um-viewer .um-mismatch").count() == 2

    pair = run_cell(page, "#step1", "H05-1234")
    assert "MRN-H05-001234" in pair and "03/07/1991" in pair

    fill_step2(page, "mother_dob")
    graded = page.locator("#step2 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()
    n = count_from_output(page)
    assert n > 1000, n

    # Step 3 waits for the solve: it is inside the on-solve scene
    assert page.locator("#step3").is_hidden()

    # Report with a thousands comma: the answer is normalized
    page.fill("#um-report-3", f"{n:,}")
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Key Reader" in dialog.inner_text()
    dialog.locator("button").click()

    page.wait_for_timeout(500)
    assert page.locator('.um-note.is-struck[data-theory="coding"]').count() == 1
    assert "ICD coding changed" in page.locator('.um-note[data-theory="coding"]').inner_text()
    scene = page.locator('.um-on-solve[data-level="3"]')
    assert scene.is_visible()
    assert "Read your keys" in scene.inner_text()
    assert page.locator(".um-on-solve .um-next a").get_attribute("href") == "level-4.html"

    flat = run_cell(page, "#step3", "smm_per_10k")
    assert re.search(r"\b2024\b", flat) and re.search(r"\b2025\b", flat)

    page.reload()
    assert page.locator('.um-report[data-level="3"].is-solved').count() == 1
    assert page.locator('.um-note.is-struck[data-theory="coding"]').count() == 1


def test_level3_wrong_column(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    fill_step2(page, "mrn")
    msg = page.locator("#step2 .exercise-grade", has_text="record numbers")
    msg.wait_for(timeout=RUN_MS)
    assert "mother_dob" in msg.inner_text()
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0


def test_level3_standalone(page, site_url):
    """A fresh browser opens Level 3 directly: nothing earlier is needed."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    out = run_cell(page, "#step1", "H05-1234")
    assert "MRN-H05-001234" in out
    hud = page.locator(".um-hud")
    assert "Level 3/" in hud.inner_text()
    assert hud.locator(".um-pip").count() == 5
    assert hud.locator(".um-pip.is-on").count() == 0
    # The story-so-far box sets the scene for a player who starts here
    sofar = page.locator(".um-sofar")
    assert sofar.count() == 1 and sofar.is_visible()


def test_memo_has_no_ids():
    """The vendor memo names no hospitals: Level 2's answer stays out of it."""
    memo = (ROOT / "data" / "evidence" / "vendor_change_notes.txt").read_text(encoding="utf-8")
    assert "H02, H05" not in memo
    assert "Applies to: Phase 1 hospitals (see ahds_migration_log.csv)" in memo


def test_level3_hint3_keeps_blank(page, site_url):
    """Hint 3 is a near-solution: the column stays a blank."""
    page.goto(site_url + LEVEL)
    hint = page.locator(".callout-tip", has_text="Hint 3")
    code = hint.locator("pre").text_content()
    assert "___" in code and "mother_dob" not in code, code
    assert "date of birth" in hint.text_content()


def test_level3_viewer_narrow(browser, site_url):
    """At 400 px both records fit on screen and each mismatch box is one line."""
    ctx = browser.new_context(viewport={"width": 400, "height": 900})
    page = ctx.new_page()
    page.goto(site_url + LEVEL)
    page.locator(".um-viewer.is-ready").wait_for(timeout=10_000)
    width = page.evaluate("document.documentElement.clientWidth")
    for cell in page.locator(".um-viewer .um-record :is(dt, dd)").all():
        box = cell.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width + 1, cell.inner_text()
    for m in page.locator(".um-viewer .um-mismatch").all():
        rects = m.evaluate("e => e.getClientRects().length")
        assert rects == 1, m.inner_text()
    ctx.close()


# ------------------------------------------- feedback round 1: clarity ----
QUESTION = ("Say a hospital's new system writes every mother's date of birth as "
            "MM/DD/YYYY. What happens to that hospital's births in the join?")
HINT_DATES = ("A join doesn\u2019t read dates the way a person does. It compares the "
              "stored text, and 03/07/1991 isn\u2019t the same text as 1991-03-07.")
REPLY = ("Right. As stored, the keys don\u2019t match, so those births find no hospital "
         "stay. Any SMM they had drops out of the rate.")
WHERE = ("Where to look: Run the Solution in Step 2. The answer is the single number "
         "it prints, n_mmdd.")
# The verbs whose first use on the page must carry a plain comment, and the
# text that comment holds
VERBS = {"filter": "filter():", "summarise": "summarise():", "str_detect": "str_detect():",
         "sum": "sum()", "substr": "substr():", "|>": "|>"}
# Step 3's preview code adds these
STEP3_VERBS = {"mutate": "mutate():", "if_else": "if_else():", "str_starts": "str_starts()",
               "str_c": "str_c()", "str_extract": "str_extract()", "str_pad": "str_pad()",
               "as.Date": "as.Date():", "coalesce": "coalesce()", "inner_join": "inner_join():",
               "group_by": "group_by():", "mean": "mean()", "round": "round()"}


def follows(page, first, second):
    """True when the element `second` comes after `first` in document order."""
    return page.evaluate("""([a, b]) => !!(document.querySelector(a)
      .compareDocumentPosition(document.querySelector(b)) & Node.DOCUMENT_POSITION_FOLLOWING)""",
                         [first, second])


def cell_lines(page, cell):
    """A code cell's lines, read from the editor's document: the editor draws
    only the lines near the window, and none while the cell is hidden."""
    # cmView is a CodeMirror internal: if a quarto-live update changes it, this fails loudly
    return page.locator(f"{cell} .cm-content").evaluate(
        "n => n.cmView.view.state.doc.toString()").split("\n")


def solve_step2(page):
    """Fill and run Step 2; return the count it prints (read from the
    output, never from a file)."""
    wait_for_webr(page, "#step2")
    fill_step2(page, "mother_dob")
    page.locator("#step2 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    return count_from_output(page)


def has_number(text, n):
    return bool(re.search(rf"(?<![\d.,]){n}(?![\d.,])", text)) or f"{n:,}" in text


def open_question(page):
    asker = page.locator(".um-dialogue:has(.um-ask-choices)")
    asker.first.wait_for(state="attached")
    assert asker.count() == 1
    nxt = asker.locator(".um-dialogue-nav button")
    for _ in range(6):                                  # the question is the last panel
        if asker.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    return asker


def test_level3_sofar(page, site_url):
    page.goto(site_url + LEVEL)
    sofar = page.locator(".um-sofar")
    assert sofar.count() == 1
    assert page.evaluate("document.querySelector('.um-banner').nextElementSibling.matches('.um-sofar')")
    text = " ".join(sofar.inner_text().replace("’", "'").split())
    for part in ("The story so far:", "What you're looking for now:", "New terms:",
                 "key:", "date format:", "SMM"):
        assert part in text, part
    # AHDS is the whole discharge system, not only the new platform
    assert "moved to the new AHDS platform" in text
    assert "AHDS is the state's hospital discharge system" in text
    assert "discharge platform (AHDS)" not in text
    # No answer as a figure: no percent, and no number but years and date parts
    assert "%" not in text
    for num in re.findall(r"\d[\d,]*", text):
        assert num in ("2024", "2025") or int(num.replace(",", "")) < 100, num


def test_level3_order(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator(".um-board h3").wait_for()
    assert page.locator(".um-board").count() == 1
    assert page.locator(".um-report").count() == 1
    assert follows(page, "#step2", ".um-report")
    assert follows(page, ".um-report", "#step3")
    assert follows(page, "#step3", ".um-board")
    assert page.locator('.um-on-solve[data-level="3"] #step3').count() == 1
    assert page.locator("#step3").is_hidden()
    # The hints sit between Step 2 and the report
    hints = page.locator(".callout-tip", has_text="Hint").all()
    assert len(hints) == 3
    for hint in hints:
        assert hint.evaluate("""n => !!(document.querySelector('#step2').compareDocumentPosition(n)
          & Node.DOCUMENT_POSITION_FOLLOWING) && !!(n.compareDocumentPosition(
          document.querySelector('.um-report')) & Node.DOCUMENT_POSITION_FOLLOWING)""")
    # Hint 1 helps with Step 2's blank without naming the column
    hint1 = page.locator(".callout-tip", has_text="Hint 1").text_content()
    assert "stays" in hint1 and "mother_dob" not in hint1 and "MRN-H05" not in hint1, hint1
    # Step 3's lead-in moved with it
    scene = page.locator('.um-on-solve[data-level="3"]')
    assert "preview of Level 4's repair" in scene.text_content()


def test_level3_not_coding_line_after_step3(page, site_url):
    page.goto(site_url + LEVEL)
    brian = page.locator(".um-dialogue", has_text=re.compile(r"So it.s not coding"))
    brian.first.wait_for(state="attached")
    assert brian.count() == 1
    assert brian.evaluate("""n => !!(document.querySelector('#step3').compareDocumentPosition(n)
      & Node.DOCUMENT_POSITION_FOLLOWING)""")


def test_level3_strike_after_step3(page, site_url):
    page.goto(site_url + LEVEL)
    n = solve_step2(page)
    assert page.locator('.um-note[data-theory="coding"]').count() == 1
    assert page.locator('.um-note.is-struck[data-theory="coding"]').count() == 0
    assert page.locator("#step3").is_hidden()          # no coding check before the solve
    page.fill("#um-report-3", str(n))
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    dialog.locator("button").click()
    struck = page.locator('.um-note.is-struck[data-theory="coding"]')
    struck.wait_for()
    assert "ICD coding changed" in struck.inner_text()
    assert struck.evaluate("""n => !!(document.querySelector('#step3').compareDocumentPosition(n)
      & Node.DOCUMENT_POSITION_FOLLOWING) && !!n.closest('.um-board')""")
    assert page.locator("#step3").is_visible()
    out = run_cell(page, "#step3", "smm_per_10k")
    assert "A tibble: 2" in out
    assert re.search(r"\b2024\b", out) and re.search(r"\b2025\b", out)


def test_level3_question(page, site_url):
    page.goto(site_url + LEVEL)
    asker = open_question(page)
    assert asker.get_attribute("data-speaker") == "robert"
    assert asker.locator("#um-ask-l3-changed-key").count() == 1
    # Asked after Step 1 (the two records side by side), before Step 2
    assert asker.evaluate("""n => !!(document.querySelector('#step1').compareDocumentPosition(n)
      & Node.DOCUMENT_POSITION_FOLLOWING) && !!(n.compareDocumentPosition(
      document.querySelector('#step2')) & Node.DOCUMENT_POSITION_FOLLOWING)""")
    labelled = asker.locator(".um-ask-choices").get_attribute("aria-labelledby")
    asked = page.locator(f"#{labelled}").text_content().replace("’", "'")
    assert " ".join(asked.split()) == QUESTION
    choices = asker.locator("button.um-ask-opt")
    assert choices.count() == 3
    choices.nth(0).click()
    assert asker.locator("p.um-ask-hint").inner_text() == HINT_DATES
    assert choices.nth(0).is_disabled()
    right = asker.locator("button.um-ask-opt", has_text="They fail to link")
    right.click()
    assert "is-right" in right.get_attribute("class")
    assert asker.locator("p.um-ask-reply").inner_text() == REPLY
    assert page.locator(".um-report.is-solved").count() == 0


def test_level3_look_cell_shows_blank_columns(page, site_url):
    page.goto(site_url + LEVEL)
    look = page.locator("#look")
    assert look.count() == 1
    assert look.locator(".exercise-grade, .exercise-editor-btn-solution").count() == 0
    assert follows(page, ".um-viewer", "#look") and follows(page, "#look", "#step1")
    wait_for_webr(page, "#look")
    caption = look.locator(".card-header, .exercise-cell-caption, .card-title").first.inner_text()
    assert caption.strip().startswith("Look at the data:"), caption
    code = "\n".join(cell_lines(page, "#look"))
    assert "glimpse(stays)" in code and "head(" in code
    out = run_cell(page, "#look", "mother_dob")
    for col in ("mother_dob", "mother_mrn", "mrn"):
        assert col in out, col
    # Nothing before Step 2's output gives away the count
    n = solve_step2(page)
    before_report = [out, page.locator(".um-sofar").inner_text(),
                     page.locator(".um-viewer").inner_text()]
    before_report += page.locator(".um-dialogue").all_text_contents()
    before_report += page.locator(".callout-tip", has_text="Hint").all_text_contents()
    # The page source (question hints and reply included) never holds it
    before_report += [page.request.get(site_url + LEVEL).text()]
    for text in before_report:
        assert not has_number(text, n), text


def _code_and_comment(line):
    code, _, comment = line.partition("#")
    return code, comment


def check_first_uses(cells, verbs):
    for verb, label in verbs.items():
        pat = re.compile(re.escape(verb) if verb == "|>" else r"(?<![\w.])" + re.escape(verb) + r"\(")
        found = False
        for lines in cells:
            uses = [i for i, ln in enumerate(lines) if pat.search(_code_and_comment(ln)[0])]
            if not uses:
                continue
            notes = [i for i, ln in enumerate(lines) if label in _code_and_comment(ln)[1]]
            assert notes and notes[0] <= uses[0], (verb, lines)
            found = True
            break
        assert found, verb


def test_level3_comments_keep_checks(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    cells = [cell_lines(page, c) for c in ("#look", "#step1", "#step2")]
    cells += [t.splitlines() for t in page.locator(".solution pre, .callout-tip pre").all_text_contents()]
    check_first_uses(cells, VERBS)
    # Step 3, shown on solve, comments its own new verbs
    step3 = cell_lines(page, "#step3")
    assert step3
    check_first_uses(cells + [step3], STEP3_VERBS)
    # The blank's comments never name the answer column
    step2 = cell_lines(page, "#step2")
    assert not any("mother_dob" in _code_and_comment(ln)[1] for ln in step2), step2
    # The commented scaffold still grades: the Solution's fill is correct,
    # known-wrong fills are not
    fill_step2(page, "mother_dob")
    page.locator("#step2 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    page.locator("#step2 .btn-exercise-editor", has_text="Start Over").click()
    page.locator("#step2 .exercise-grade").wait_for(state="detached", timeout=RUN_MS)
    fill_step2(page, "admit_date")
    page.locator("#step2 .exercise-grade", has_text="dates of the hospital stay").wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0
    page.locator("#step2 .btn-exercise-editor", has_text="Start Over").click()
    page.locator("#step2 .exercise-grade").wait_for(state="detached", timeout=RUN_MS)
    fill_step2(page, "mrn")
    page.locator("#step2 .exercise-grade", has_text="record numbers").wait_for(timeout=RUN_MS)


def test_level3_code_fits_presenter_editor(page, site_url):
    """No editor scrolls sideways at 1280 px in Presenter view, Step 3 included."""
    page.set_viewport_size({"width": 1280, "height": 720})
    inject(page, [], skipped=(3,))
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step3")
    scrollers = page.locator(".cm-scroller")
    assert scrollers.count() >= 4
    for i in range(scrollers.count()):
        s = scrollers.nth(i)
        s.scroll_into_view_if_needed()            # CodeMirror draws lines near the window
        page.wait_for_timeout(200)
        cell, sw, cw = s.evaluate("n => [n.closest('[id]') && n.closest('[id]').id, n.scrollWidth, n.clientWidth]")
        assert sw <= cw, (cell, sw, cw)


def test_level3_hint3_grades(page, site_url):
    """A stuck player who pastes Hint 3 and fills the blank as the Solution
    does is graded correct."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    hint = page.locator(".callout-tip", has_text="Hint 3").locator("pre").text_content()
    # The same fill the Solution uses (quarto-live keeps the Solution out of
    # the page until asked, so the other tests use this column too)
    assert hint.count("___") == 1, hint
    set_code(page, "#step2", hint.replace("___", "mother_dob"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)


def submit_report(page, value):
    page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
    page.fill("#um-report-3", value)
    page.locator("#um-report-3").press("Enter")
    page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")


def test_level3_where_and_skip(page, site_url):
    page.goto(site_url + LEVEL)
    n = solve_step2(page)
    report = page.locator(".um-report")
    where = report.locator(".um-where")
    assert where.count() == 1 and where.is_hidden()
    submit_report(page, "1")
    assert where.is_hidden()
    submit_report(page, "2")
    assert where.is_visible()
    assert " ".join(where.inner_text().split()) == WHERE
    assert page.locator(".um-skip").count() == 0 or not page.locator(".um-skip").is_visible()
    submit_report(page, "3")
    page.locator(".um-skip").click()
    scene = page.locator('.um-on-solve[data-level="3"]')
    assert scene.is_visible()
    answers = page.locator(".um-answer")
    assert answers.count() >= 1
    for a in answers.all():
        assert a.inner_text() == "(skipped)"
    # Robert's line reads sensibly with "(skipped)" in it
    robert = scene.locator('.um-dialogue[data-speaker="robert"]').first
    assert "(skipped)" in robert.text_content()
    assert "(skipped) records" not in robert.text_content()
    for part in (scene, page.locator(".um-board"), page.locator(".um-hud"), report,
                 page.locator(".um-sofar")):
        assert not has_number(part.inner_text(), n), part
    assert page.locator(".um-report.is-solved").count() == 0


def test_level3_skip_shows_step3(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    step3 = page.locator("#step3")
    assert step3.is_hidden()
    for value in ("1", "2", "3"):
        submit_report(page, value)
    page.locator(".um-skip").click()
    step3.wait_for()
    assert step3.is_visible()
    out = run_cell(page, "#step3", "smm_per_10k")
    assert re.search(r"\b2024\b", out) and re.search(r"\b2025\b", out)
    assert page.locator('.um-note[data-theory="coding"]').count() == 1
    assert page.locator('.um-note.is-struck[data-theory="coding"]').count() == 0


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_level3_axe_question_and_skip(page, site_url, scheme):
    """Level 3 with its question answered and its report skipped: the reply,
    the where-to-look line, Step 3 and the skipped scene pass axe."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [], skipped=(3,), asked=("l3-changed-key",))
    open_page(page, site_url + LEVEL)
    assert page.locator(".um-ask-reply").count() == 1
    assert page.locator('.um-on-solve[data-level="3"]').is_visible()
    assert page.locator("#step3").is_visible()
    assert page.locator(".um-report .um-where").is_visible()
    assert axe_problems(page) == []


# ------------------------------------------ teaching picture: key compare ----
def test_level3_keycompare_in_viewer(page, site_url):
    """The character-by-character comparison sits in the Case file 03 viewer,
    directly after the two record cards, and reuses that record's values."""
    page.goto(site_url + LEVEL)
    page.locator(".um-viewer.is-ready").wait_for(timeout=10_000)
    kc = page.locator(".um-viewer .um-keycompare.is-ready")
    assert kc.count() == 1 and page.locator(".um-keycompare").count() == 1
    assert kc.is_visible()
    assert kc.evaluate("n => n.previousElementSibling.classList.contains('um-record-pair')")
    pair = page.locator(".um-viewer .um-record-pair").inner_text()
    values = kc.locator(".um-kc-value").all_text_contents()
    assert values == ["MRN-H05-001234", "H05-1234", "1991-03-07", "03/07/1991"]
    for v in values:
        assert v in pair, v
    top = kc.locator(".um-kc-chars .um-kc-row").nth(0)
    assert "".join(top.locator(".um-kc-cell.is-only").all_text_contents()) == "MRN-00"
    assert kc.locator(".um-kc-chars .um-kc-row").nth(1).locator(".um-kc-cell.is-gap").count() == 6
    # Each date chip carries its part's letter, so month and day are not told
    # apart by color alone
    pairs = "ns => ns.map(n => [n.querySelector('.um-kc-letter').textContent, n.querySelector('.um-kc-digits').textContent])"
    assert kc.locator(".um-kc-key .um-kc-chip").evaluate_all(pairs) == [["Y", "year"], ["M", "month"], ["D", "day"]]
    dates = kc.locator(".um-kc-parts .um-kc-row:not(.um-kc-key) .um-kc-date")
    assert dates.nth(0).locator(".um-kc-chip").evaluate_all(pairs) == [["Y", "1991"], ["M", "03"], ["D", "07"]]
    assert dates.nth(1).locator(".um-kc-chip").evaluate_all(pairs) == [["M", "03"], ["D", "07"], ["Y", "1991"]]
    assert all(t.strip()[0] in "YMD" for t in kc.locator(".um-kc-parts .um-kc-chip").all_inner_texts())
    assert kc.locator(".um-kc-letter:visible").count() == 9
    # The screen-reader text is unchanged
    assert "AHDS discharge: 03/07/1991 (month, day, year)" in " ".join(
        kc.locator(".um-kc-parts .visually-hidden").text_content().split())
    note = kc.locator(".um-kc-note").text_content()
    assert "solid orange border" in note and "dashed" in note
    assert kc.locator(".um-take").inner_text().startswith("The point: a join compares the stored text exactly.")


def test_level3_keycompare_gives_nothing_new_away(page, site_url):
    """It names no column (Step 2's blank), and holds no count: every digit in
    it comes from the two record cards above it."""
    page.goto(site_url + LEVEL)
    page.locator(".um-viewer.is-ready").wait_for(timeout=10_000)
    kc = page.locator(".um-keycompare")
    text = kc.evaluate("n => n.textContent")
    for name in ("mother_dob", "mother_mrn", "mrn", "facility_id", "n_mmdd", "str_detect"):
        assert name not in text, name
    assert kc.locator("code").count() == 0
    shown = set(re.findall(r"\d+", text))
    assert shown <= {"05", "001234", "1234", "1991", "03", "07", "0", "1", "2", "3", "4", "5", "00"}, shown


def test_level3_keycompare_fits_400(browser, site_url):
    ctx = browser.new_context(viewport={"width": 400, "height": 900})
    try:
        page = ctx.new_page()
        page.goto(site_url + LEVEL)
        page.locator(".um-viewer.is-ready").wait_for(timeout=10_000)
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        screen = page.locator(".um-viewer-screen")
        assert screen.evaluate("n => n.scrollWidth <= n.clientWidth + 1")     # no sideways scroll inside either
        cells = page.locator(".um-keycompare .um-kc-cell")
        assert cells.count() == 28
        for cell in cells.all():
            box = cell.bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= 400.5, box
    finally:
        ctx.close()
