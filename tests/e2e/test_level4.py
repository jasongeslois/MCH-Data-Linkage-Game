"""Level 4, played end to end against the rendered site in _site/.

Like the other level tests, these download webR and its packages, so they
need network access. No answer value is written here: the repaired 2025 match
rate is read from the learner's Step 5 output at runtime.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

import pytest

from progress_state import inject
from test_a11y_audit import axe_problems, open_page

LEVEL = "/levels/level-4.html"
WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000
ONE_TO_ONE_ERROR = "must match at most 1 row"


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


def fill_blanks(page, cell, values):
    """Fill the cell's ___ blanks in order, then run it."""
    code = page.locator(f"{cell} .cm-content").inner_text()
    assert code.count("___") == len(values), code
    for v in values:
        code = code.replace("___", v, 1)
    set_code(page, cell, code)
    page.locator(f"{cell} .exercise-editor-btn-run-code").click()


def test_level4_flow(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")

    # The record viewer shows the vendor memo with the date format circled
    viewer = page.locator(".um-viewer")
    assert "RECORD VIEWER · CASE FILE 04" in viewer.inner_text()
    assert "MM/DD/YYYY" in page.locator(".um-viewer .um-circle").first.inner_text()

    # Step 1: the date format
    fill_blanks(page, "#step1", ["%m/%d/%Y"])
    graded = page.locator("#step1 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()

    # Step 2: the MRN repair
    out = run_cell(page, "#step2", "mrn_fixed")
    assert "MRN-H0" in out

    # Step 3: the join asserts, and stops
    err = run_cell(page, "#step3", ONE_TO_ONE_ERROR)
    assert "left_join" in err

    # Step 4: the duplicates are antepartum stays
    dup = run_cell(page, "#step4", "antepartum")
    assert "delivery" in dup

    # Step 5: two blanks
    fill_blanks(page, "#step5", ["delivery", "stay_id"])
    graded = page.locator("#step5 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()

    result = page.locator("#step5 .exercise-cell-output", has_text="2025").first.inner_text()
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", result)
    assert m, result
    percent = int((Decimal(m.group(1)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    assert percent > 90, result

    # The repaired strips: Level 1's three pairs, all matched now
    pairs = page.locator(".um-linkage .um-pair")
    assert pairs.count() == 3
    assert page.locator(".um-linkage .um-pair.is-matched").count() == 3
    strips = page.locator(".um-linkage").inner_text()
    assert "MRN-H05-030852" in strips and "AB25-000098" in strips

    page.fill("#um-report-4", f"{percent}%")
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Link Smith" in dialog.inner_text()
    dialog.locator("button").click()

    scene = page.locator('.um-on-solve[data-level="4"]')
    assert scene.is_visible()
    assert "Make joins assert" in scene.inner_text()
    assert page.locator(".um-on-solve .um-next a").get_attribute("href") == "level-5.html"
    assert f"{percent}%" in page.locator(".um-card.is-open").inner_text()

    page.reload()
    assert page.locator('.um-report[data-level="4"].is-solved').count() == 1
    assert page.locator('.um-on-solve[data-level="4"]').is_visible()


def test_level4_ddmm_trap(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    fill_blanks(page, "#step1", ["%d/%m/%Y"])
    msg = page.locator("#step1 .exercise-grade", has_text="Check the vendor's date format.")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level4_wrong_stay_type(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step5")
    fill_blanks(page, "#step5", ["antepartum", "stay_id"])
    msg = page.locator("#step5 .exercise-grade", has_text="delivery stay")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step5 .exercise-grade.alert-success").count() == 0


def test_level4_one_to_one_error_shown(page, site_url):
    """Step 3 stops with dplyr's relationship error, and the page keeps working."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step3")
    err = run_cell(page, "#step3", ONE_TO_ONE_ERROR)
    assert "left_join" in err
    # The next cell still runs
    out = run_cell(page, "#step4", "antepartum")
    assert "stay_type" in out


def test_level4_standalone(page, site_url):
    """A fresh browser opens Level 4 directly: nothing earlier is needed."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    out = run_cell(page, "#step2", "mrn_fixed")
    assert "MRN-H0" in out
    hud = page.locator(".um-hud")
    assert "Level 4/" in hud.inner_text()
    assert hud.locator(".um-pip").count() == 5
    assert hud.locator(".um-pip.is-on").count() == 0
    # The story-so-far box catches up a player who starts here
    sofar = page.locator(".um-sofar")
    assert sofar.count() == 1 and sofar.is_visible()
    assert page.evaluate("document.querySelector('.um-banner').nextElementSibling.matches('.um-sofar')")
    text = " ".join(sofar.inner_text().split())
    for lead in ("The story so far:", "What you're looking for now:", "New terms:"):
        assert lead in text.replace("’", "'"), lead
    for term in ("parse", "coalesce()", "assert"):
        assert term in text, term
    assert "SMM" in text and "match" in text
    # No figure from this level or an earlier report
    assert not re.search(r"\d+\s*%", text), text


def test_level4_hint3_keeps_blanks(page, site_url):
    """Hint 3 is the full pipeline, with the date format and stay type left blank."""
    page.goto(site_url + LEVEL)
    hint = page.locator(".callout-tip", has_text="Hint 3")
    code = hint.locator("pre").text_content()
    assert code.count("___") == 2, code
    assert "%m/%d/%Y" not in code and '"delivery"' not in code, code


def test_level4_step1_needs_stays_fixed(page, site_url):
    """The page's own stays_fixed (built for Steps 3 and 4) can't grade a Step 1
    cell that doesn't build the table itself."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    set_code(page, "#step1", "stays |> select(mother_dob) |> slice_head(n = 5)")
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    msg = page.locator("#step1 .exercise-grade", has_text="Keep the stays_fixed <- line")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level4_memo_is_the_vendors(page, site_url):
    """The memo is the vendor's release notes, which Jessica brought in Level 3."""
    page.goto(site_url + LEVEL)
    text = page.locator(".um-viewer").inner_text().replace("’", "'")
    assert "The vendor's release notes (which Jessica brought in Level 3)" in text, text
    assert "Jessica's vendor notes" not in text


# ------------------------------------------ teach before asking (G3-G12) ----
QUESTION_ID = "l4-silent-ddmm"
QUESTION = "A day-first format runs on this file without an error. Why is that the dangerous kind of mistake?"
HINT_SLOW = ("Speed isn\u2019t the problem. Look at the DD/MM trap box: what does 03/07/1991 "
             "turn into?")
REPLY = ("Right. A day of 12 or less still makes a real date, just the wrong one. Those "
         "births would miss their hospital stay with no warning. The match rate would "
         "drop again, and the SMM rate with it, on paper.")
WHERE = ("Where to look: Run the Solution in Step 5. The answer is the match value "
         "in the 2025 row, as a whole percent.")
STEP1_ANSWER = "%m/%d/%Y"
# The verbs whose first use on the page must carry a plain comment, and the
# text that comment starts with
VERBS = {"mutate": "mutate():", "coalesce": "coalesce():", "as.Date": "as.Date():",
         "select": "select():", "slice_head": "slice_head():", "left_join": "left_join():",
         "filter": "filter():", "group_by": "group_by():", "summarise": "summarise():",
         "|>": "|>", "str_starts": "str_starts():", "str_extract": "str_extract():",
         "str_pad": "str_pad():", "str_c": "str_c():", "if_else": "if_else():",
         "count": "count():", "semi_join": "semi_join():", "is.na": "is.na():",
         "mean": "mean():", "head": "head():", "tail": "tail():", "glimpse": "glimpse():",
         "c": "c():", "%in%": "%in%", "substr": "substr()", "as.integer": "as.integer()"}
OPERATORS = {"|>", "%in%"}
# Every code block the player sees, in page order: editors, the worked example,
# Solutions and Hints
CODE_JS = """() => Array.from(document.querySelectorAll(
  'main :is(.cm-content, .um-dateformats pre, .exercise-solution pre, .callout-tip pre)'))
  .map(n => n.matches('.cm-content')
    ? Array.from(n.querySelectorAll('.cm-line')).map(l => l.textContent).join('\\n')
    : n.textContent)"""


def follows(page, first, second):
    """True when `second` comes after `first` in the page."""
    return page.evaluate("""([a, b]) => !!(document.querySelector(a)
      .compareDocumentPosition(document.querySelector(b)) & Node.DOCUMENT_POSITION_FOLLOWING)""",
                         [first, second])


def _code_and_comment(line):
    code, _, comment = line.partition("#")
    return code, comment


def solve_step5(page):
    """Run Step 5 with both blanks filled; return the whole 2025 percent, read
    from the learner's own output (never from a file)."""
    wait_for_webr(page, "#step5")
    fill_blanks(page, "#step5", ["delivery", "stay_id"])
    page.locator("#step5 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    result = page.locator("#step5 .exercise-cell-output", has_text="2025").first.inner_text()
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", result)
    assert m, result
    return int((Decimal(m.group(1)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def open_question(page):
    """Step Robert's dialogue to its last panel, the question."""
    box = page.locator(".um-dialogue:has(.um-ask-choices)")
    assert box.count() == 1
    assert box.get_attribute("data-speaker") == "robert"
    nxt = box.locator(".um-dialogue-nav button")
    for _ in range(6):
        if box.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    return box


def test_level4_date_teaching_before_step1(page, site_url):
    page.goto(site_url + LEVEL)
    block = page.locator(".um-dateformats")
    assert block.count() == 1
    assert follows(page, ".um-dateformats", "#step1")
    # After the memo, so the player has the vendor's layout in hand
    assert follows(page, ".um-viewer", ".um-dateformats")
    rows = [[c.strip() for c in r.locator("td").all_inner_texts()]
            for r in block.locator("table tbody tr").all()]
    assert len(rows) >= 3, rows
    pairs = {}
    for r in rows:
        written = next((c for c in r if re.fullmatch(r"[\d./-]+", c)), None)
        fmt = next((c for c in r if c.startswith('"%')), None)
        assert written and fmt, r
        pairs[written] = fmt
    assert pairs.get("1999-09-22") == '"%Y-%m-%d"', pairs
    text = " ".join(block.inner_text().split())
    for code, meaning in (("%Y", "year"), ("%m", "month"), ("%d", "day")):
        assert re.search(re.escape(code) + r"[^%]{0,40}" + meaning, text), code
    # The worked example: a layout that is neither the registry's nor the vendor's
    example = block.locator("pre").first.text_content()
    assert '"22.09.1999"' in example and '"%d.%m.%Y"' in example, example
    assert "as.Date(" in example
    # Teaches the codes, never the answer (nor the day-first trap, which comes after)
    raw = block.evaluate("n => n.textContent")
    assert STEP1_ANSWER not in raw and "%d/%m/%Y" not in raw


def test_level4_memo_states_layout(page, site_url):
    """The memo itself (the viewer's code block, not the note under it) says,
    in words, how the vendor writes dates of birth; the circle still finds
    its text."""
    page.goto(site_url + LEVEL)
    page.locator(".um-viewer.is-ready").wait_for(timeout=10_000)
    memo = page.locator(".um-viewer pre")
    assert memo.count() == 1
    text = " ".join(memo.inner_text().split())
    assert "MM/DD/YYYY" in page.locator(".um-viewer pre .um-circle").first.inner_text()
    assert re.search(r"month, then (the )?day, then (the )?four-digit year,? separated by slashes",
                     text), text
    assert STEP1_ANSWER not in text


def test_level4_ddmm_trap_after_step1(page, site_url):
    page.goto(site_url + LEVEL)
    trap = page.locator(".callout.um-explainer", has_text="The DD/MM trap")
    assert trap.count() == 1
    trap.evaluate("n => n.setAttribute('data-test-trap', '1')")
    assert follows(page, "#step1", "[data-test-trap]")
    assert follows(page, "[data-test-trap]", "#step2")


def test_level4_grepl_checks_unchanged(page, site_url):
    """With the comments in place, the Step 1 check still finds a leftover
    blank and the day-first format: the comments hold neither string."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    code = page.locator("#step1 .cm-content").inner_text()
    comments = [_code_and_comment(ln)[1] for ln in code.splitlines() if "#" in ln]
    assert len(comments) >= 3, code
    for c in comments:
        assert "___" not in c and "%d/%m/%Y" not in c and STEP1_ANSWER not in c, c
    # Untouched cell: the "fill in the blank" message
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    page.locator("#step1", has_text=re.compile("fill in (a|the) blank", re.I)).wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0
    # Day first: the tailored message
    fill_blanks(page, "#step1", ["%d/%m/%Y"])
    page.locator("#step1 .exercise-grade", has_text="Check the vendor's date format.").wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level4_look_cell_shows_blank_columns(page, site_url):
    page.goto(site_url + LEVEL)
    look = page.locator("#look")
    assert look.count() == 1
    assert look.locator(".exercise-grade, .exercise-editor-btn-solution").count() == 0
    assert follows(page, ".um-viewer", "#look")
    assert follows(page, "#look", "#step1")
    wait_for_webr(page, "#look")
    caption = look.locator(".card-header, .exercise-cell-caption, .card-title").first.inner_text()
    assert caption.strip().startswith("Look at the data:"), caption
    code = look.locator(".cm-content").inner_text()
    assert "head(" in code and "glimpse(stays)" in code, code
    out = run_cell(page, "#look", "stay_type")
    assert "stay_id" in out and "stay_type" in out
    # The registry's layout and the vendor's both show up
    assert re.search(r"\d{4}-\d{2}-\d{2}", out) and re.search(r"\d{2}/\d{2}/\d{4}", out), out
    # The note under the cell says what to notice
    assert "Notice" in look.inner_text()
    # Step 2 still runs after a reload, without the look cell
    page.reload()
    wait_for_webr(page, "#step2")
    assert "MRN-H0" in run_cell(page, "#step2", "mrn_fixed")


def test_level4_comments_keep_checks(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step5")
    cells = page.evaluate(CODE_JS)
    for verb, label in VERBS.items():
        pat = re.compile(re.escape(verb) if verb in OPERATORS else r"(?<![\w.])" + re.escape(verb) + r"\(")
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
    # No comment gives a blank away
    for cell in cells:
        for ln in cell.splitlines():
            c = _code_and_comment(ln)[1]
            assert "stay_id" not in c and "delivery" not in c and "smm_flag" not in c, ln
            assert "___" not in c and STEP1_ANSWER not in c, ln
    # The commented scaffolds still grade: right fills correct, wrong ones not
    fill_blanks(page, "#step1", [STEP1_ANSWER])
    page.locator("#step1 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    code1 = page.locator("#step1 .cm-content").inner_text()
    set_code(page, "#step1", code1.replace(STEP1_ANSWER, "%Y/%m/%d"))
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    page.locator("#step1 .exercise-grade", has_text="Not quite").wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0
    code5 = page.locator("#step5 .cm-content").inner_text()
    fill_blanks(page, "#step5", ["delivery", "stay_id"])
    page.locator("#step5 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    set_code(page, "#step5", code5.replace("___", "delivery", 1).replace("___", "birth_id"))
    page.locator("#step5 .exercise-editor-btn-run-code").click()
    page.locator("#step5 .exercise-grade", has_text="Not quite").wait_for(timeout=RUN_MS)
    assert page.locator("#step5 .exercise-grade.alert-success").count() == 0
    set_code(page, "#step5", code5.replace("___", "antepartum", 1).replace("___", "stay_id"))
    page.locator("#step5 .exercise-editor-btn-run-code").click()
    page.locator("#step5 .exercise-grade", has_text="delivery stay").wait_for(timeout=RUN_MS)


def test_level4_code_fits_presenter_editor(page, site_url):
    """Comments keep the lines short: no editor scrolls sideways at 1280 px
    in Presenter view."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step5")
    widths = page.evaluate("""Array.from(document.querySelectorAll('.cm-scroller'))
      .map(n => [n.closest('[id]') && n.closest('[id]').id, n.scrollWidth, n.clientWidth])""")
    assert widths
    for cell, sw, cw in widths:
        assert sw <= cw, (cell, sw, cw)


def test_level4_where_and_skip(page, site_url):
    page.goto(site_url + LEVEL)
    percent = solve_step5(page)
    report = page.locator(".um-report")
    where = report.locator(".um-where")
    assert where.count() == 1 and where.is_hidden()
    wrong = [str(v) for v in range(1, 10) if v != percent][:3]

    def submit(value):
        page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
        page.fill("#um-report-4", value)
        page.locator("#um-report-4").press("Enter")
        page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")

    submit(wrong[0])
    assert where.is_hidden()
    submit(wrong[1])
    assert where.is_visible()
    assert " ".join(where.inner_text().split()) == WHERE
    assert page.locator(".um-skip").count() == 0 or not page.locator(".um-skip").is_visible()
    submit(wrong[2])
    page.locator(".um-skip").click()
    scene = page.locator('.um-on-solve[data-level="4"]')
    assert scene.is_visible()
    answers = page.locator(".um-answer")
    assert answers.count() >= 1
    for a in answers.all():
        assert a.inner_text() == "(skipped)"
    text = page.locator("body").inner_text()
    assert f"{percent}%" not in text
    assert "(skipped)%" not in text                     # the span is not glued to a unit
    for part in (scene, page.locator(".um-board"), page.locator(".um-hud")):
        assert not re.search(rf"(?<![\d.,]){percent}(?![\d.,])", part.inner_text()), part
    assert page.locator(".um-report.is-solved").count() == 0


def test_level4_question(page, site_url):
    page.goto(site_url + LEVEL)
    box = open_question(page)
    # After the DD/MM trap box, before Step 2
    box.evaluate("n => n.setAttribute('data-test-ask', '1')")
    assert follows(page, "#step1", "[data-test-ask]")
    assert follows(page, "[data-test-ask]", "#step2")
    labelled = box.locator(".um-ask-choices").get_attribute("aria-labelledby")
    assert page.locator(f"#{labelled}").text_content().strip() == QUESTION
    choices = box.locator("button.um-ask-opt")
    assert choices.count() == 3
    choices.nth(0).click()
    assert box.locator("p.um-ask-hint").inner_text() == HINT_SLOW
    assert choices.nth(0).is_disabled()
    choices.nth(1).click()
    assert "is-right" in choices.nth(1).get_attribute("class")
    assert box.locator("p.um-ask-reply").inner_text() == REPLY
    # The question never touches the level, and names no figure
    assert page.locator(".um-report.is-solved").count() == 0
    assert not re.search(r"\d+\s*%", box.inner_text())


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_level4_axe_question_and_skip(page, site_url, scheme):
    """Level 4 with its dialogue question answered and its report skipped:
    the reply, the where-to-look line, the date block and the skipped scene
    pass axe too."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [], skipped=(4,), asked=(QUESTION_ID,))
    open_page(page, site_url + LEVEL)
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    assert page.locator(".um-ask-reply").count() == 1
    assert page.locator('.um-on-solve[data-level="4"]').is_visible()
    assert page.locator(".um-report .um-where").is_visible()
    assert page.locator(".um-dateformats").is_visible()
    assert axe_problems(page) == []


def test_level4_lead_ins_tie_to_rate(page, site_url):
    """Steps 2 and 4 say why they matter to the rate, not only what the code does."""
    page.goto(site_url + LEVEL)
    text = " ".join(page.locator("main").inner_text().split()).replace("\u2019", "'")
    step2 = text[text.index("Step 2: Repair the record numbers"):text.index("Step 2: Rebuild")]
    assert "Until the record numbers match, those births can't find their stay either" in step2, step2
    assert "already applied Step 1's date repair" in step2, step2
    step4 = text[text.index("Step 4: Find the duplicates"):text.index("Step 4: Stays that share")]
    assert "A birth matched to two stays would be counted twice in the rate." in step4, step4


def test_level4_step1_answer_only_in_its_solution(page, site_url):
    """Before Step 1 is answered, the vendor's format appears in no visible
    code except Step 1's own Solution (read from it here, not typed)."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step5")
    # quarto-live keeps each Solution, hidden, in an .exercise-solution box
    solution = page.locator(".exercise-solution pre").first.text_content()
    formats = re.findall(r'as\.Date\(mother_dob, "([^"]+)"\)', solution)
    answer = [f for f in formats if f != "%Y-%m-%d"]
    assert len(answer) == 1, solution
    answer = answer[0]
    codes = page.evaluate("""() => Array.from(document.querySelectorAll('main :is(.cm-content, pre)'))
      .filter(n => !n.closest('.exercise-solution, .solution') && !n.closest('.um-on-solve'))
      .map(n => n.textContent)""")
    assert len(codes) >= 6
    for code in codes:
        assert answer not in code, code
    # Step 2 still runs on its own and shows the repaired record numbers
    out = run_cell(page, "#step2", "mrn_fixed")
    assert "MRN-H0" in out


# ---------------------------------------------- teaching picture: fan-out ----
FAN_OFF = "1 birth went in. 2 rows came out."
FAN_ON = "1 birth went in. 1 row came out."


def open_fanout(page, site_url):
    page.goto(site_url + LEVEL)
    fan = page.locator(".um-fanout.is-ready")
    fan.wait_for(timeout=10_000)
    return fan


def test_level4_fanout_after_step4(page, site_url):
    """One birth, two stays: after Step 4's closing paragraph, before Step 5."""
    fan = open_fanout(page, site_url)
    assert page.locator(".um-fanout").count() == 1
    assert fan.is_visible()
    before = fan.evaluate("n => n.previousElementSibling.textContent.replace(/\\s+/g, ' ').trim()")
    assert before.endswith("A birth belongs with its delivery stay."), before
    assert follows(page, "#step4", ".um-fanout")
    assert follows(page, ".um-fanout", "#step5")
    assert fan.evaluate("n => n.closest('section').querySelector('h2').textContent.trim()").startswith("Step 4")
    stays = fan.locator(".um-fan-stay")
    assert stays.count() == 2
    assert "Delivery stay" in stays.nth(0).inner_text()
    assert "Antepartum stay" in stays.nth(1).inner_text()      # the level's own word
    assert "earlier admission" not in fan.inner_text().lower()
    assert fan.locator("tbody tr:visible").count() == 2
    assert fan.locator(".um-fanout-count").inner_text() == FAN_OFF
    assert fan.locator(".um-take:visible").inner_text().startswith("The point: a join keeps every match.")


def test_level4_fanout_toggle_says_what_the_level_does(page, site_url):
    fan = open_fanout(page, site_url)
    btn = fan.locator("button.um-fanout-toggle")
    assert btn.get_attribute("aria-pressed") == "false"
    assert btn.inner_text().strip() == "Keep delivery stays only"
    assert fan.locator(".um-fanout-count").evaluate("n => n.closest('[role=status]') !== null")
    btn.focus()
    page.keyboard.press("Enter")
    assert btn.get_attribute("aria-pressed") == "true"
    assert fan.locator(".um-fanout-count").inner_text() == FAN_ON
    assert fan.locator("tbody tr:visible").count() == 1
    on = " ".join(fan.locator(".um-take:visible").inner_text().split())
    assert on.startswith("With delivery stays only: ")
    assert 'relationship = "one-to-one"' in on
    assert "would stop with an error" in on
    assert "Filtered out" in fan.locator(".um-fan-stay.is-extra").inner_text()
    page.keyboard.press("Space")
    assert btn.get_attribute("aria-pressed") == "false"
    assert fan.locator(".um-fanout-count").inner_text() == FAN_OFF
    assert fan.locator("tbody tr:visible").count() == 2


def test_level4_fanout_keeps_step5_blanks(page, site_url):
    """In both states the picture shows no code that fills a Step 5 blank and
    names no hospital-stay column."""
    fan = open_fanout(page, site_url)
    texts = [fan.evaluate("n => n.textContent")]
    fan.locator(".um-fanout-toggle").click()
    texts.append(fan.evaluate("n => n.textContent"))
    for text in texts:
        assert "stay_type" not in text
        assert not re.search(r"[\"']delivery[\"']", text)
        for col in ("stay_id", "admit_date", "discharge_date", "smm_flag", "is.na"):
            assert col not in text, col
    assert fan.locator("code").all_text_contents() == ['relationship = "one-to-one"']


def test_level4_fanout_fits_400(browser, site_url):
    ctx = browser.new_context(viewport={"width": 400, "height": 900})
    try:
        page = ctx.new_page()
        fan = open_fanout(page, site_url)
        fan.scroll_into_view_if_needed()
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        box = fan.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 400.5, box
        assert fan.locator(".um-fan svg").is_hidden()
        assert fan.locator(".um-fan-stay").nth(1).is_visible()
        check_values_stay_whole(fan)
    finally:
        ctx.close()


def check_values_stay_whole(fan):
    """No ID or date is split across two lines, in the strips or the table."""
    held = fan.locator(".um-fan-strip .um-nb, tbody td .um-nb").evaluate_all(
        "ns => ns.map(n => [n.textContent, getComputedStyle(n).whiteSpace, n.getClientRects().length])")
    values = {v for v, _, _ in held}
    assert {"MRN-H05-017724", "2025-04-05", "2025-04-04", "2025-03-10"} <= values, values
    for value, white_space, line_boxes in held:
        assert white_space == "nowrap" and line_boxes == 1, (value, white_space, line_boxes)


@pytest.mark.parametrize("pres", [False, True])
def test_level4_fanout_values_stay_whole(page, site_url, pres):
    if pres:
        page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    fan = open_fanout(page, site_url)
    assert "birth on 2025-04-05" in fan.locator(".um-fan-birth").inner_text()
    assert "born" not in fan.inner_text()
    check_values_stay_whole(fan)
