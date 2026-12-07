"""Level 5, played end to end against the rendered site in _site/.

Like the other level tests, these download webR and its packages, so they
need network access. No answer value is written here: the corrected 2025 SMM
rate is read from the learner's Step 1 output, and the unrepaired (draft)
rate from the page's rate card, at runtime.
"""
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from playwright.sync_api import expect

from progress_state import inject
from test_engine_pictures import check_draft_smm_is_narrower
from test_a11y_audit import axe_problems, open_page

ROOT = Path(__file__).resolve().parents[2]
LEVEL = "/levels/level-5.html"
WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000
GUARD_ERROR = "match_rate > 0.9 is not TRUE"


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


def editor_code(page, cell):
    """A code cell's text, read from the editor's document: the editor draws
    only the lines near the window, and none while the cell is hidden."""
    # cmView is a CodeMirror internal: if a quarto-live update changes it, this fails loudly
    return page.locator(f"{cell} .cm-content").evaluate("n => n.cmView.view.state.doc.toString()")


def fill_blanks(page, cell, values):
    """Fill the cell's ___ blanks in order, then run it."""
    code = editor_code(page, cell)
    assert code.count("___") == len(values), code
    for v in values:
        code = code.replace("___", v, 1)
    set_code(page, cell, code)
    page.locator(f"{cell} .exercise-editor-btn-run-code").click()


def whole(text):
    """Round a printed number half up to a whole number, as the report expects."""
    return int(Decimal(text).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def solve_step1(page):
    fill_blanks(page, "#step1", ['delivery', "0.9"])
    graded = page.locator("#step1 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()
    result = page.locator("#step1 .exercise-cell-output", has_text="2025").first.inner_text()
    m = re.search(r"\b2025\s+(\d+(?:\.\d+)?)", result)
    assert m, result
    return whole(m.group(1))


def test_level5_flow(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")

    viewer = page.locator(".um-viewer")
    assert "RECORD VIEWER · CASE FILE 05" in viewer.inner_text()
    card = viewer.locator(".um-answer")
    assert card.inner_text() == "?"
    assert "Draft (Sarah's script):" in viewer.inner_text().replace("\u2019", "'")
    assert "Published" not in viewer.inner_text()

    rate = solve_step1(page)
    assert 50 < rate < 150, rate

    page.fill("#um-report-5", str(rate))
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Defensible Number" in dialog.inner_text()
    dialog.locator("button").click()

    assert card.inner_text() == str(rate)
    scene = page.locator('.um-on-solve[data-level="5"]')
    expect(scene).to_be_visible()
    text = scene.inner_text().replace("\u2019", "'")   # Quarto curls apostrophes
    assert "Correcting a number before it's published" in text
    for part in ("What happened", "The corrected estimate", "The fix", "The new QA check"):
        assert part in text, part
    assert "about 3–4% of births in each year still don't link to a hospital stay" in text.lower()
    assert "may be slightly low" in text
    assert "by year and by hospital" in text
    assert "hold the" not in text   # Brian's line is new, not Levels 1 and 3's

    # The before/after table is part of the briefing, after the solve
    table = run_cell(page, "#before-after", "corrected")
    m = re.search(r"\b2025\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", table)
    assert m and "draft" in table, table
    assert whole(m.group(2)) == rate
    link = page.locator(".um-on-solve .um-next a")
    assert link.get_attribute("href") == "../ending.html"
    assert "Closing the case" in link.inner_text()
    assert f"Corrected 2025 SMM: {rate} per 10,000" in page.locator(".um-card.is-open").inner_text()

    page.reload()
    assert page.locator('.um-report[data-level="5"].is-solved').count() == 1
    assert page.locator(".um-viewer .um-answer").inner_text() == str(rate)


def test_level5_wrong_tailored(page, site_url):
    """Reporting the unrepaired (draft) 2025 rate gets the tailored message."""
    page.goto(site_url + LEVEL)
    card = page.locator(".um-viewer").inner_text().replace("\u2019", "'")
    m = re.search(r"Draft \(Sarah's script\):\s*(\d+(?:\.\d+)?)", card)
    assert m, card
    draft = whole(m.group(1))
    page.fill("#um-report-5", str(draft))
    page.click("button:has-text('Report')")
    msg = page.locator(".um-report .um-feedback", has_text="unrepaired number")
    msg.first.wait_for()
    assert page.locator('.um-report[data-level="5"].is-solved').count() == 0


def test_level5_guard_demo(page, site_url):
    """Step 2: the guard on Sarah's original join stops the 2025 run."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    out = run_cell(page, "#step2", GUARD_ERROR)
    assert "stopped" in out


def test_level5_threshold_message(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    fill_blanks(page, "#step1", ["delivery", "1"])
    msg = page.locator("#step1 .exercise-grade", has_text="clearly too low, for example 0.9")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level5_needs_link_smm(page, site_url):
    """The page's own link_smm (used by the briefing's table) can't grade a cell that
    doesn't define the function itself."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    set_code(page, "#step1", "link_smm(births, stays)")
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    msg = page.locator("#step1 .exercise-grade", has_text="link_smm <- function")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level5_needs_link_smm_defined(page, site_url):
    """The right table, built without defining the function, is not enough."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    code = editor_code(page, "#step1")
    code = code.replace("___", "delivery", 1).replace("___", "0.9", 1)
    body = code.split("{", 1)[1].rsplit("}", 1)[0]
    set_code(page, "#step1", body)
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    msg = page.locator("#step1 .exercise-grade", has_text="link_smm <- function")
    msg.wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level5_standalone(page, site_url):
    """A fresh browser opens Level 5 directly: nothing earlier is needed."""
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    hud = page.locator(".um-hud")
    assert "Level 5/" in hud.inner_text()
    assert hud.locator(".um-pip.is-on").count() == 0
    # The story-so-far box catches up a player who starts here
    sofar = page.locator(".um-sofar")
    assert sofar.count() == 1
    expect(sofar).to_be_visible()
    assert page.evaluate("document.querySelector('.um-banner').nextElementSibling.matches('.um-sofar')")
    text = " ".join(sofar.inner_text().split())
    for lead in ("The story so far:", "What you're looking for now:", "New terms:"):
        assert lead in text.replace("\u2019", "'"), lead
    for term in ("guard", "stopifnot()"):
        assert term in text, term
    assert "SMM" in text and "per 10,000" in text
    # No figure from this level or an earlier report
    assert not re.search(r"\d+\s*%", text), text
    assert not re.search(r"\d+\.\d", text), text
    # The before/after table waits in the solved scene: it can't skip the exercise
    assert page.locator("#before-after").count() == 1
    assert page.locator('.um-on-solve[data-level="5"] #before-after').count() == 1
    expect(page.locator("#before-after")).to_be_hidden()
    rate = solve_step1(page)
    assert rate > 0


def test_level5_hint3_keeps_blanks(page, site_url):
    page.goto(site_url + LEVEL)
    hint = page.locator(".callout-tip", has_text="Hint 3")
    code = hint.locator("pre").text_content()
    assert code.count("___") == 2, code
    assert '"delivery"' not in code and "0.9)" not in code, code


@pytest.mark.parametrize("level", range(1, 6))
def test_every_level_opens_with_a_question(level):
    """Each level has an interactive dialogue question (.um-ask) before the
    report box, replacing the static 'Question for the room' callouts."""
    html = (ROOT / "_site" / "levels" / f"level-{level}.html").read_text(encoding="utf-8")
    assert "Question for the room" not in html, level
    assert "um-question" not in html, level
    m = re.search(rf'class="um-ask" data-id="l{level}-[^"]+"', html)
    assert m, level
    assert m.start() < html.index('class="um-report"'), level


# ------------------------------------------ teach before asking (G3-G12) ----
QUESTION_ID = "l5-guard-limits"
QUESTION = "Before I count on this guard: what could still get past it?"
OPT_BREAK = "A break as large as this year\u2019s, at four hospitals"
HINT_BIG = ("That’s the break Step 2 shows: a drop that large pulls the overall rate "
            "under 0.9, so the guard stops the run.")
REPLY = ("Right. The guard checks one match rate for all hospitals and both years "
         "together. A small hospital’s births are a small share of the total, so a "
         "break there barely moves that rate. That’s why the pipeline will also check "
         "the match rate by year and by hospital.")
WHERE = ("Where to look: Run the Solution in Step 1. The answer is smm_per_10k in the "
         "2025 row, rounded to a whole number.")
# The verbs whose first use on the page must carry a plain comment, and the
# text that comment starts with
VERBS = {"load_case_file": "load_case_file():", "glimpse": "glimpse():",
         "function": "function(", "|>": "|>", "filter": "filter():", "%in%": "%in%",
         "c": "c():", "mutate": "mutate():", "as.integer": "as.integer()",
         "substr": "substr()", "as.Date": "as.Date():", "left_join": "left_join():",
         "repair_mrn": "repair_mrn()", "repair_dob": "repair_dob()",
         "mean": "mean():", "is.na": "is.na():", "stopifnot": "stopifnot():",
         "group_by": "group_by():", "summarise": "summarise():", "sum": "sum()",
         "n": "n()", "tryCatch": "tryCatch():", "cat": "cat():",
         "conditionMessage": "conditionMessage()", "tibble": "tibble():",
         "round": "round():"}
OPERATORS = {"|>", "%in%"}
# Every code block the player sees, in page order: editors, Solutions and Hints
# (editors read from their documents; cmView is a CodeMirror internal)
CODE_JS = """() => Array.from(document.querySelectorAll(
  'main :is(.cm-content, .exercise-solution pre, .callout-tip pre)'))
  .map(n => n.matches('.cm-content') ? n.cmView.view.state.doc.toString() : n.textContent)"""


def follows(page, first, second):
    """True when `second` comes after `first` in the page."""
    return page.evaluate("""([a, b]) => !!(document.querySelector(a)
      .compareDocumentPosition(document.querySelector(b)) & Node.DOCUMENT_POSITION_FOLLOWING)""",
                         [first, second])


def _code_and_comment(line):
    code, _, comment = line.partition("#")
    return code, comment


def open_question(page):
    """Step Linda's question dialogue to its last panel, the question."""
    box = page.locator(".um-dialogue:has(.um-ask-choices)")
    assert box.count() == 1
    assert box.get_attribute("data-speaker") == "linda"
    nxt = box.locator(".um-dialogue-nav button")
    for _ in range(6):
        if box.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    return box


def no_rate(text, rate):
    """The whole-number rate doesn't stand alone anywhere in `text` (a longer
    number such as a decimal that starts with the same digits doesn't count)."""
    return not re.search(rf"(?<![\d.,]){rate}(?![\d.,])", text)


def test_level5_look_cell_shows_blank_columns(page, site_url):
    page.goto(site_url + LEVEL)
    look = page.locator("#look")
    assert look.count() == 1
    assert look.locator(".exercise-grade, .exercise-editor-btn-solution").count() == 0
    assert follows(page, ".um-viewer", "#look")
    assert follows(page, "#look", "#step1")
    wait_for_webr(page, "#look")
    caption = look.locator(".card-header, .exercise-cell-caption, .card-title").first.inner_text()
    assert caption.strip().startswith("Look at the data:"), caption
    code = editor_code(page, "#look")
    assert "glimpse(births)" in code and "glimpse(stays)" in code, code
    out = run_cell(page, "#look", "stay_type")
    assert "stay_type" in out and "stay_id" in out and "smm_flag" in out
    assert "Notice" in look.inner_text()
    # Nothing in the look cell computes a rate
    assert "smm_per_10k" not in code and "10000" not in code


def test_level5_comments_keep_checks(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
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
    # No comment gives a blank away, or trips the check's own text matches
    for cell in cells:
        for ln in cell.splitlines():
            c = _code_and_comment(ln)[1]
            assert "delivery" not in c and "antepartum" not in c and "0.9" not in c, ln
            assert "___" not in c and "match_rate" not in c, ln
    # The commented scaffold still grades: the right fill is correct, wrong ones not
    code = editor_code(page, "#step1")
    fill_blanks(page, "#step1", ["delivery", "0.9"])
    page.locator("#step1 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    set_code(page, "#step1", code.replace("___", "antepartum", 1).replace("___", "0.9", 1))
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    page.locator("#step1 .exercise-grade", has_text="delivery stay").wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0
    set_code(page, "#step1", code.replace("___", "delivery", 1).replace("___", "1", 1))
    page.locator("#step1 .exercise-editor-btn-run-code").click()
    page.locator("#step1 .exercise-grade", has_text="clearly too low").wait_for(timeout=RUN_MS)
    assert page.locator("#step1 .exercise-grade.alert-success").count() == 0


def test_level5_code_fits_presenter_editor(page, site_url):
    """Comments keep the lines short: no editor scrolls sideways at 1280 px
    in Presenter view."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    inject(page, [5])      # the before/after cell in the solved scene is drawn too
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    scrollers = page.locator(".cm-scroller")
    assert scrollers.count() >= 4
    for i in range(scrollers.count()):
        sc = scrollers.nth(i)
        # The editor draws only the lines near the window: bring each into view
        # and measure every part of it
        sc.scroll_into_view_if_needed()
        sc.evaluate("n => n.closest('.cm-editor').scrollIntoView({block: 'end'})")
        page.wait_for_timeout(100)
        cell, sw, cw = sc.evaluate("n => [n.closest('[id]') && n.closest('[id]').id, n.scrollWidth, n.clientWidth]")
        assert sw <= cw, (cell, sw, cw)


def test_level5_where_and_skip(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    rate = solve_step1(page)
    report = page.locator(".um-report")
    where = report.locator(".um-where")
    assert where.count() == 1 and where.is_hidden()
    wrong = [str(v) for v in range(1, 10) if v != rate][:3]

    def submit(value):
        page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
        page.fill("#um-report-5", value)
        page.locator("#um-report-5").press("Enter")
        page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")

    submit(wrong[0])
    assert where.is_hidden()
    submit(wrong[1])
    expect(where).to_be_visible()
    assert " ".join(where.inner_text().split()) == WHERE
    assert page.locator(".um-skip").count() == 0 or not page.locator(".um-skip").is_visible()
    submit(wrong[2])
    page.locator(".um-skip").click()
    scene = page.locator('.um-on-solve[data-level="5"]')
    scene.wait_for(state="visible")
    answers = page.locator(".um-answer")
    assert answers.count() >= 3       # the rate card, Linda's line, the field lesson
    for a in answers.all():
        assert a.inner_text() == "(skipped)"
    text = " ".join(page.locator("main").inner_text().split())
    assert "(skipped) per" not in text      # the span is not glued to a unit
    # Step 1's own output still holds the rate; nothing else on the page does
    step1 = page.locator("#step1").inner_text()
    outside = text.replace(" ".join(step1.split()), "")
    assert no_rate(outside, rate), rate
    for part in (scene, page.locator(".um-board"), page.locator(".um-hud")):
        assert no_rate(part.inner_text(), rate), part
    assert page.locator(".um-report.is-solved").count() == 0


def test_level5_rate_card_skipped(page, site_url):
    """After a skip, the rate card reads "Corrected: (skipped)", and the
    solved scene's own text never states the corrected rate: only the
    before/after cell, which the player runs, prints it."""
    inject(page, [], skipped=(5,))
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    card = " ".join(page.locator(".um-viewer").inner_text().split())
    assert "Corrected: (skipped)" in card, card
    scene = page.locator('.um-on-solve[data-level="5"]')
    expect(scene).to_be_visible()
    static = scene.evaluate("""n => { const c = n.cloneNode(true);
      c.querySelectorAll('.cell, .exercise-cell, pre, .cm-editor, [id=before-after]').forEach(x => x.remove());
      return c.textContent; }""")
    static = " ".join(static.split())
    assert "(skipped) per" not in static
    for sentence in ("The corrected 2025 rate per 10,000 hospital births: (skipped).",
                     "the 2025 rate per 10,000 hospital births is (skipped), close to"):
        assert sentence in static.replace("’", "'"), (sentence, static)
    # Read the real rate from the learner's own run, never from a file
    rate = solve_step1(page)
    assert no_rate(static, rate), rate
    # The before/after table is the player's to run, after the skip
    table = run_cell(page, "#before-after", "corrected")
    m = re.search(r"\b2025\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", table)
    assert m and whole(m.group(2)) == rate, table


def test_level5_question(page, site_url):
    page.goto(site_url + LEVEL)
    box = open_question(page)
    # After the guard demo (Step 2), before the report box
    box.evaluate("n => n.setAttribute('data-test-ask', '1')")
    assert follows(page, "#step2", "[data-test-ask]")
    assert follows(page, "[data-test-ask]", ".um-report")
    labelled = box.locator(".um-ask-choices").get_attribute("aria-labelledby")
    assert page.locator(f"#{labelled}").text_content().strip() == QUESTION
    choices = box.locator("button.um-ask-opt")
    assert choices.count() == 3
    choices.nth(0).click()
    assert box.locator("p.um-ask-hint").inner_text() == HINT_BIG
    assert choices.nth(0).is_disabled()
    choices.nth(1).click()
    assert "is-right" in choices.nth(1).get_attribute("class")
    assert box.locator("p.um-ask-reply").inner_text() == REPLY
    # The question never touches the level, and names no figure
    assert page.locator(".um-report.is-solved").count() == 0
    assert not re.search(r"\d+\s*%|\d+\.\d", box.inner_text())


def test_level5_question_guard(page, site_url):
    """Linda's question is about what the guard can and can't catch, and the
    page doesn't answer it before she asks."""
    page.goto(site_url + LEVEL)
    box = open_question(page)
    assert box.locator(".um-ask-choices").get_attribute("aria-labelledby") == f"um-ask-{QUESTION_ID}"
    choices = [c.inner_text() for c in box.locator("button.um-ask-opt").all()]
    assert any("one small hospital" in c for c in choices), choices
    # Two of the four hospitals in the break are among the smallest: not "big"
    assert choices[0] == OPT_BREAK, choices
    # The caveat (one overall rate can hide a break at one hospital) isn't on
    # the page before the question: the reply and the field lesson carry it
    box.evaluate("n => n.setAttribute('data-test-ask', '1')")
    before = page.evaluate("""() => { const q = document.querySelector('[data-test-ask]');
      return Array.from(document.querySelectorAll('main p, main li'))
        .filter(p => !q.contains(p) && (p.compareDocumentPosition(q) & Node.DOCUMENT_POSITION_FOLLOWING))
        .map(p => p.textContent.replace(/\\s+/g, ' ')).join(' '); }""")
    assert "by hospital" not in before and "one small hospital" not in before, before
    lesson = " ".join(page.locator('.um-on-solve[data-level="5"] .um-lesson').text_content().split())
    assert "by year and by hospital" in lesson, lesson
    # Nor in the plain text right after the question
    after = page.evaluate("""() => { const q = document.querySelector('[data-test-ask]');
      let n = q.nextElementSibling;
      return n ? n.textContent.replace(/\\s+/g, ' ') : ''; }""")
    assert "small hospital" not in after, after


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_level5_axe_question_and_skip(page, site_url, scheme):
    """Level 5 with its dialogue question answered and its report skipped:
    the reply, the where-to-look line and the skipped scene pass axe too."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [], skipped=(5,), asked=(QUESTION_ID,))
    open_page(page, site_url + LEVEL)
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    assert page.locator(".um-ask-reply").count() == 1
    expect(page.locator('.um-on-solve[data-level="5"]')).to_be_visible()
    expect(page.locator(".um-report .um-where")).to_be_visible()
    expect(page.locator(".um-sofar")).to_be_visible()
    assert axe_problems(page) == []


@pytest.mark.parametrize("level", range(1, 6))
def test_question_attributes_use_curly_quotes(level):
    """Pandoc curls quotes in text but not inside data-hint / data-reply, so
    those are typed curly: no straight apostrophe between letters, and no
    straight double quote, in any rendered .um-opt attribute."""
    from html.parser import HTMLParser

    found = []

    class Opts(HTMLParser):
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if "um-opt" in (a.get("class") or "").split():
                found.extend(v for k, v in attrs if k in ("data-hint", "data-reply"))

    html = (ROOT / "_site" / "levels" / f"level-{level}.html").read_text(encoding="utf-8")
    Opts().feed(html)
    assert len(found) == 3, (level, found)
    for value in found:
        assert not re.search(r"[A-Za-z]'[A-Za-z]", value), value
        assert '"' not in value, value


# ------------------------------------------------ teaching picture: flow ----
FLOW_SEL = '.um-on-solve[data-level="5"] .um-flow'


def test_level5_flow_hidden_before_solve(page, site_url):
    """The births bar sketch belongs to the solved scene: with nothing solved
    it is on the page and not shown."""
    page.goto(site_url + LEVEL)
    page.locator(".um-hud").wait_for()
    flow = page.locator(FLOW_SEL)
    assert flow.count() == 1
    assert page.locator(".um-flow").count() == 1
    expect(flow).to_be_hidden()


@pytest.mark.parametrize("how", ["solved", "skipped"])
def test_level5_flow_shown_after_solve_or_skip(page, site_url, how):
    inject(page, [5] if how == "solved" else [], skipped=() if how == "solved" else (5,))
    page.goto(site_url + LEVEL)
    flow = page.locator(FLOW_SEL + ".is-ready")
    expect(flow).to_be_visible()
    assert flow.locator(".um-flow-year").all_inner_texts() == ["2024", "2025 draft", "2025 repaired"]
    assert "Sketch, not to scale" in flow.locator(".um-flow-caption").inner_text()
    assert flow.locator(".um-flow-legend li").count() == 3
    take = flow.locator(".um-take").inner_text()
    assert take.startswith("The point: ")
    text = flow.inner_text()
    assert "%" not in text and not re.search(r"\d\s*percent", text)
    # Nothing in the sketch is a figure: only the year labels hold digits
    assert set(re.findall(r"\d+", text)) <= {"2024", "2025"}, text
    # Drawn widths come from the page source and are the same either way
    widths = flow.locator(".um-flow-row").nth(1).locator(".um-flow-seg").evaluate_all(
        "ns => ns.map(n => n.style.flexBasis)")
    assert widths == ["6%", "", "50%"], widths
    assert "the SMM that was always there is now counted," in " ".join(take.split())


@pytest.mark.parametrize("width,pres", [(400, False), (400, True), (1280, False), (1280, True)])
def test_level5_flow_draft_smm_segment_is_narrower(browser, site_url, width, pres):
    """The sketch's sentence says a smaller share of births had SMM found in
    the draft year: its amber segment is drawn clearly narrower than 2024's
    at a phone width and in Presenter view."""
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    try:
        page = ctx.new_page()
        if pres:
            page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
        inject(page, [5])
        page.goto(site_url + LEVEL)
        flow = page.locator(FLOW_SEL + ".is-ready")
        flow.scroll_into_view_if_needed()
        expect(flow).to_be_visible()
        assert page.evaluate("document.documentElement.classList.contains('um-presenter')") == pres
        segs = check_draft_smm_is_narrower(flow)
        assert len(segs) == 3
        if width == 400:
            assert not any(seg["label"] for seg in segs), segs
    finally:
        ctx.close()


def test_level5_flow_fits_400(browser, site_url):
    ctx = browser.new_context(viewport={"width": 400, "height": 900})
    try:
        page = ctx.new_page()
        inject(page, [5])
        page.goto(site_url + LEVEL)
        flow = page.locator(FLOW_SEL + ".is-ready")
        flow.scroll_into_view_if_needed()
        expect(flow).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        box = flow.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 400.5, box
    finally:
        ctx.close()
