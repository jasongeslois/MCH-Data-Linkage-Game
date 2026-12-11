"""Level 1, played end to end against the rendered site in _site/.

These tests download webR and its packages from the public servers, so they
need network access and take a minute or two each. No answer value is written
here: the test reads the learner's real result from the cell output.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

import pytest
from playwright.sync_api import expect

from progress_state import inject
from test_engine_pictures import check_draft_smm_is_narrower

LEVEL = "/levels/level-1.html"
WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000


def wait_for_webr(page, cell):
    """webR is ready once the cell's Run Code button is enabled."""
    page.locator(f"{cell} .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)


def run_cell(page, cell, expect):
    """Click Run Code and wait until the cell's output contains `expect`."""
    page.locator(f"{cell} .exercise-editor-btn-run-code").click()
    # Results land in the output area; R errors in an error callout.
    out = page.locator(f"{cell} :is(.exercise-cell-output, .callout-important)", has_text=expect)
    out.first.wait_for(timeout=RUN_MS)
    return out.first.inner_text()


def set_code(page, cell, code):
    """Replace a cell's code the way a learner would: select all, then type."""
    page.locator(f"{cell} .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)


def test_level1_flow(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")

    # Step 1: the former analyst's script, by year
    out = run_cell(page, "#step1", "2025")
    assert "A tibble: 2" in out
    assert re.search(r"\b2024\b", out) and re.search(r"\b2025\b", out)

    # Step 2: fill the blank and check
    code = page.locator("#step2 .cm-content").inner_text()
    assert "___" in code
    set_code(page, "#step2", code.replace("___", "stay_id"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    graded = page.locator("#step2 .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()

    # Read the real 2025 match rate from the learner's own output
    result = page.locator("#step2 .exercise-cell-output", has_text="2025").first.inner_text()
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", result)
    assert m, result
    printed = m.group(1)                    # the unrounded proportion R prints
    percent = int((Decimal(printed) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    # The rounded whole percent is accepted too (checked without submitting)
    for typed in (str(percent), f"{percent}%"):
        status = page.evaluate("v => UM_ANSWER.checkAnswer(v, UM_ANSWERS[1]).then(r => r.status)", typed)
        assert status == "correct", typed

    # A learner types exactly what R printed
    page.fill("#um-report-1", printed)
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert "Join Inspector" in dialog.inner_text()
    dialog.locator("button").click()

    assert page.locator('.um-note.is-struck[data-theory="real-drop"]').count() == 1
    card = page.locator(".um-card.is-open")
    assert card.count() == 1
    assert f"{percent}%" in card.inner_text()
    scene = page.locator('.um-on-solve[data-level="1"]')
    assert scene.is_visible()
    assert scene.locator(".um-answer").first.inner_text() == str(percent)

    page.reload()
    assert page.locator(".um-report.is-solved").count() == 1
    assert page.locator('.um-note.is-struck[data-theory="real-drop"]').count() == 1
    assert scene.is_visible()


def test_level1_exercise_feedback_smm_flag(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    # Running with the blank still in place: quarto-live's parse check explains
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2", has_text="fill in a blank").wait_for(timeout=RUN_MS)

    code = page.locator("#step2 .cm-content").inner_text()
    set_code(page, "#step2", code.replace("___", "smm_flag"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    msg = page.locator("#step2 .exercise-grade", has_text="stay_id")
    msg.wait_for(timeout=RUN_MS)
    assert "smm_flag" in msg.inner_text()


def test_level1_exercise_feedback_inverted_and_reassigned(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    code = page.locator("#step2 .cm-content").inner_text()

    # Inverted flag: the share that did NOT match
    set_code(page, "#step2", code.replace("!is.na(___)", "is.na(stay_id)"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade", has_text="didn't match").wait_for(timeout=RUN_MS)

    # Reassigning linked must not move the expected value: keeping only
    # matched rows gives match = 1 in both years, which is not correct.
    set_code(page, "#step2", "linked <- filter(linked, !is.na(stay_id))\n"
             + code.replace("___", "stay_id"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    graded = page.locator("#step2 .exercise-grade", has_text="Not quite")
    graded.wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0


TARGETS_JS = """
() => {
  const a = document.activeElement;
  if (!a) return null;
  let kind = null;
  if (a.matches('.um-presenter-btn')) kind = 'presenter';
  else if (a.matches('.um-dialogue .um-btn')) kind = 'next';
  else if (a.matches('.um-replay')) kind = 'replay';
  else if (a.matches('.um-glossary .callout-header[role=button]')) kind = 'glossary';
  else if (a.matches('.callout-header[role=button]')) kind = 'hint:' + a.getAttribute('aria-label');
  else if (a.matches('#um-report-1')) kind = 'report';
  if (!kind) return null;
  const all = Array.from(document.querySelectorAll('*'));
  return { kind, pos: all.indexOf(a), outline: getComputedStyle(a).outlineStyle };
}
"""


def test_level1_keyboard(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator(".exercise-editor").nth(1).wait_for(timeout=WEBR_READY_MS)
    page.locator(".um-report form").wait_for()

    seen = []
    for _ in range(150):
        page.keyboard.press("Tab")
        hit = page.evaluate(TARGETS_JS)
        if hit and (not seen or seen[-1]["pos"] != hit["pos"]):
            seen.append(hit)
        if hit and hit["kind"] == "report":
            break

    kinds = [h["kind"] for h in seen]
    assert "presenter" in kinds
    assert "glossary" in kinds
    assert "next" in kinds
    assert "replay" in kinds
    assert sum(k.startswith("hint:") for k in kinds) == 3, kinds
    assert kinds[-1] == "report", kinds
    positions = [h["pos"] for h in seen]
    assert positions == sorted(positions), kinds          # DOM order
    for h in seen:
        assert h["outline"] != "none", h

    # Tabbing past the exercise must not have pressed its buttons
    assert page.locator(".exercise-solution:not(.d-none)").count() == 0
    assert page.locator(".um-report .um-feedback").get_attribute("role") == "status"


def test_level1_csv_missing(context, site_url):
    context.route("**/data/births.csv", lambda route: route.abort())
    page = context.new_page()
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step1")
    out = run_cell(page, "#step1", "Case file not found")
    assert "births.csv" in out
    # R stops at the first error, so no confusing follow-on errors
    assert "object 'births' not found" not in page.locator("#step1").inner_text()


# ---------------------------------------------------------------- polish ----
NAVY = "rgb(27, 42, 65)"       # --um-console #1B2A41
CREAM = "rgb(244, 235, 217)"   # --um-ink #F4EBD9

INJECT_GRADE_JS = """
kind => {
  const host = document.querySelector('#step2');
  const box = document.createElement('div');
  box.className = 'alert exercise-grade alert-' + kind;
  box.id = 'fake-grade-' + kind;
  const span = document.createElement('span');
  span.className = 'exercise-feedback';
  span.innerHTML = '<p>Not quite. Check <code>stay_id</code> and <a href="#step2">step 2</a>.</p>';
  box.appendChild(span);
  host.appendChild(box);
  const cs = getComputedStyle(box);
  const before = getComputedStyle(box, '::before');
  const code = getComputedStyle(box.querySelector('code'));
  const link = getComputedStyle(box.querySelector('a'));
  return { bg: cs.backgroundColor, color: cs.color, borderLeft: cs.borderLeftWidth,
           borderColor: cs.borderLeftColor, mark: before.content,
           codeColor: code.color, codeBg: code.backgroundColor, linkColor: link.color,
           dark: document.body.classList.contains('quarto-dark') };
}
"""


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_exercise_feedback_boxes_match_game(page, site_url, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(site_url + LEVEL)
    page.wait_for_selector("#step2")
    marks = {}
    borders = set()
    for kind in ("danger", "warning", "info", "success"):
        s = page.evaluate(INJECT_GRADE_JS, kind)
        assert s["dark"] == (scheme == "dark")
        assert s["bg"] == NAVY, (kind, s)
        assert s["color"] == CREAM, (kind, s)
        assert s["borderLeft"] == "6px", (kind, s)
        assert s["linkColor"] != NAVY and s["codeColor"] != s["codeBg"], s
        marks[kind] = s["mark"]
        borders.add(s["borderColor"])
    assert '"✗"' in marks["danger"] and '"✓"' in marks["success"]
    assert '"!"' in marks["warning"] and '"ℹ"' in marks["info"]
    assert len(borders) == 4


def test_level1_linkage_cards_not_clipped(page, site_url):
    page.set_viewport_size({"width": 1280, "height": 720})
    page.goto(site_url + LEVEL)
    page.wait_for_selector(".um-linkage.is-ready")
    assert page.evaluate("document.querySelector('.um-linkage').classList.contains('is-armed')")
    js = """() => {
      const box = document.querySelector('.um-linkage').getBoundingClientRect();
      return Array.from(document.querySelectorAll('.um-linkage .um-strip-birth')).map(s => {
        const r = s.getBoundingClientRect(); return [r.left - box.left, box.right - r.right];
      });
    }"""
    for left, right in page.evaluate(js):
        assert left >= 0 and right >= 0


def test_level1_section_keys_skip_editor_and_input(page, site_url):
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    page.locator("#step2 .cm-content").wait_for(timeout=WEBR_READY_MS)

    # From the top, N goes to the first h2 after the HUD: the case briefing
    page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
    page.keyboard.press("n")
    assert page.evaluate("document.activeElement.matches('main h2')")
    assert "Case briefing" in page.evaluate("document.activeElement.textContent")

    # Typing n in the code editor types, it does not jump
    editor = page.locator("#step2 .cm-content")
    before = editor.inner_text().count("n")
    editor.click()
    page.keyboard.type("n")
    assert page.evaluate("!!document.activeElement.closest('.cm-editor')")
    assert editor.inner_text().count("n") == before + 1

    page.focus("#um-report-1")
    page.keyboard.type("n")
    assert page.evaluate("document.activeElement.id") == "um-report-1"


def test_level1_section_nav_covers_nothing(page, site_url):
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    page.locator("#step2 .exercise-editor-btn-run-code").wait_for(timeout=WEBR_READY_MS)
    nav = page.locator(".um-section-nav")
    assert nav.is_visible()
    targets = page.locator(".exercise-editor-btn-run-code, .um-report")
    for i in range(targets.count()):
        t = targets.nth(i)
        # Worst case: the target sits at the bottom of the window
        t.evaluate("n => window.scrollTo(0, n.getBoundingClientRect().bottom + window.scrollY - innerHeight + 8)")
        a = t.bounding_box()
        b = nav.bounding_box()
        overlap = not (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                       or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"])
        assert not overlap, (i, a, b)


def test_level1_banner_and_portraits(page, site_url):
    """The Level 1 banner sits under the HUD and is decorative; portraits draw at 192 px."""
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(site_url + LEVEL)
    banner = page.locator(".um-banner.is-ready")
    banner.wait_for()
    assert banner.get_attribute("aria-hidden") == "true"
    assert banner.locator("[data-sprite]").get_attribute("data-sprite") == "banner_l1"
    # Directly after the HUD
    assert page.evaluate("document.querySelector('.um-hud').nextElementSibling.matches('.um-banner')")
    w, h = banner.locator("svg").evaluate("n => [n.getBoundingClientRect().width, n.getBoundingClientRect().height]")
    assert abs(w / h - 4) < 0.05 and w > 600
    sizes = page.evaluate("""Array.from(document.querySelectorAll('.um-portrait .um-sprite'))
      .filter(n => n.getClientRects().length).map(n => n.getBoundingClientRect().width)""")
    assert sizes and all(s == 192 for s in sizes), sizes


def test_level1_number_is_a_draft(page, site_url):
    """Brian holds the release, so the number was never published: Level 1 calls
    it the draft release's number."""
    page.goto(site_url + LEVEL)
    subtitle = page.locator(".subtitle").inner_text()
    assert "draft release" in subtitle, subtitle
    assert "published" not in page.locator("main").inner_text().lower()


# --------------------------------------------- briefing and first-level clarity ----
GLOSSARY_TERMS = ["linkage", "discharge record", "ICD code", "MRN", "facility_id", "stay_id",
                  "match rate", "per 10,000"]
QUESTION = "Before we believe a drop that big, what would you check first?"
HINT_CARE = ("Care rarely halves a rate in one year. Think about where the number came from: "
             "a script that joins two files.")
REPLY = ("Right. If fewer births found their hospital stay, fewer SMM cases would show up, "
         "and the rate would fall on paper.")
WHERE = ("Where to look: Run the Solution in Step 2. The answer is the match value in the "
         "2025 row, as a whole percent (0.25 would be 25).")
# The verbs whose first use on the page must carry a plain comment, and the
# text that comment starts with
VERBS = {"filter": "filter():", "mutate": "mutate():", "left_join": "left_join():",
         "group_by": "group_by():", "summarise": "summarise():", "|>": "|>",
         "is.na": "is.na():", "mean": "mean():"}


def solve_step2(page):
    """Run Step 2 with the blank filled; return the unrounded 2025 match
    proportion R printed and the whole percent (read from the output, never
    from a file)."""
    wait_for_webr(page, "#step2")
    code = page.locator("#step2 .cm-content").inner_text()
    set_code(page, "#step2", code.replace("___", "stay_id"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    result = page.locator("#step2 .exercise-cell-output", has_text="2025").first.inner_text()
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", result)
    assert m, result
    printed = m.group(1)
    return printed, int((Decimal(printed) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def test_level1_briefing_first(page, site_url):
    page.goto(site_url + LEVEL)
    brief = page.locator(".um-briefing")
    assert brief.count() == 1
    assert brief.locator("h2").first.inner_text().strip() == "Case briefing"
    # Before the first dialogue, right after the banner
    assert page.evaluate("""() => {
      const b = document.querySelector('.um-briefing');
      const d = document.querySelector('.um-dialogue');
      return !!(b.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING);
    }""")
    assert page.evaluate("document.querySelector('.um-banner').nextElementSibling.matches('.um-briefing')")
    text = brief.text_content()
    for phrase in ("serious, unexpected complications", "per 10,000 hospital births", "Atlantis Postpartum Survey"):
        assert phrase in text, phrase
    # The two-box picture has a text alternative
    pic = brief.locator(".um-linkpic")
    if pic.count():
        assert pic.get_attribute("role") == "img"
        label = pic.get_attribute("aria-label") or ""
        assert "birth record" in label.lower() and "discharge record" in label.lower(), label


def test_level1_dob_is_the_mothers(page, site_url):
    """On a birth record, "date of birth" alone reads as the infant's: the
    picture, its text alternative and the left-join paragraph say the mother's."""
    page.goto(site_url + LEVEL)
    pic = page.locator(".um-briefing .um-linkpic")
    birth_box = " ".join(pic.locator(".um-linkpic-box").first.inner_text().split()).replace("\u2019", "'")
    assert "mother's MRN and date of birth" in birth_box, birth_box
    label = pic.get_attribute("aria-label").replace("\u2019", "'")
    assert "the mother's MRN and her date of birth" in label, label
    text = " ".join(page.locator("main").inner_text().split()).replace("\u2019", "'")
    para = text[text.index("A left join keeps every birth."):]
    para = para[:para.index("(NA)") + 4]
    assert "(hospital, mother's MRN and mother's date of birth)" in para, para


def test_level1_viewer_points_to_step1(page, site_url):
    """Case file 01 says Step 1 runs the same steps, with a note on each one;
    the script in the viewer itself stays as Sarah wrote it."""
    page.goto(site_url + LEVEL)
    viewer = page.locator(".um-viewer")
    note = " ".join(viewer.inner_text().split()).replace("\u2019", "'")
    assert "Step 1 below runs the same steps, with a note on each one." in note, note
    assert "filter():" not in viewer.locator("pre").first.text_content()


def test_level1_glossary_terms(page, site_url):
    page.goto(site_url + LEVEL)
    gloss = page.locator(".um-briefing .callout.um-glossary")
    assert gloss.count() == 1
    title = gloss.locator(".callout-title-container").evaluate(
        "n => { const c = n.cloneNode(true); c.querySelectorAll('.screen-reader-only').forEach(x => x.remove());"
        " return c.textContent.trim(); }")
    assert title == "Terms used in this game", title
    body = gloss.locator(".callout-collapse")
    assert not body.is_visible()                       # collapsed to start
    terms = [t.strip().rstrip(":") for t in gloss.locator("li > strong:first-child").all_text_contents()]
    assert terms == GLOSSARY_TERMS, terms
    # One plain line per term
    for li in gloss.locator("li").all():
        assert len(li.text_content().strip()) > 20 and "\n" not in li.text_content().strip()
    header = gloss.locator(".callout-header")
    header.wait_for()
    page.wait_for_function("document.querySelector('.um-glossary .callout-header').getAttribute('role') === 'button'")
    header.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('.um-glossary .callout-collapse').classList.contains('show')")
    expect(body).to_be_visible()                       # waits out Bootstrap's slide
    assert header.get_attribute("aria-expanded") == "true"


def test_level1_question_replaces_callout(page, site_url):
    page.goto(site_url + LEVEL)
    assert page.locator(".um-question").count() == 0
    assert "Question for the room" not in page.locator("main").text_content()
    # Linda's opening dialogue (the second one) ends with the question
    linda = page.locator(".um-dialogue").nth(1)
    assert linda.get_attribute("data-speaker") == "linda"
    linda.locator(".um-ask-choices").wait_for(state="attached")
    nxt = linda.locator(".um-dialogue-nav button")
    for _ in range(6):                                  # the question is the last panel
        if linda.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    labelled = linda.locator(".um-ask-choices").get_attribute("aria-labelledby")
    assert page.locator(f"#{labelled}").text_content().strip() == QUESTION
    assert linda.locator(".um-dialogue-text p").last.inner_text().strip() == QUESTION


def test_level1_question(page, site_url):
    page.goto(site_url + LEVEL)
    linda = page.locator(".um-dialogue:has(.um-ask-choices)")
    assert linda.count() == 1
    nxt = linda.locator(".um-dialogue-nav button")
    for _ in range(6):
        if linda.locator("button.um-ask-opt").first.is_visible():
            break
        nxt.click()
    choices = linda.locator("button.um-ask-opt")
    assert choices.count() == 3
    assert choices.nth(0).is_visible()
    choices.nth(0).click()
    assert linda.locator("p.um-ask-hint").inner_text() == HINT_CARE
    assert choices.nth(0).is_disabled()
    choices.nth(1).click()
    assert "is-right" in choices.nth(1).get_attribute("class")
    assert linda.locator("p.um-ask-reply").inner_text() == REPLY
    # The question never touches the level
    assert page.locator(".um-report.is-solved").count() == 0


def test_level1_look_cell_shows_blank_columns(page, site_url):
    page.goto(site_url + LEVEL)
    look = page.locator("#look")
    assert look.count() == 1
    assert look.locator(".exercise-grade, .exercise-editor-btn-solution").count() == 0
    # The look cell comes before Step 1, after the case file
    assert page.evaluate("""() => !!(document.querySelector('#look')
      .compareDocumentPosition(document.querySelector('#step1')) & Node.DOCUMENT_POSITION_FOLLOWING)""")
    wait_for_webr(page, "#look")
    caption = look.locator(".card-header, .exercise-cell-caption, .card-title").first.inner_text()
    assert caption.strip().startswith("Look at the data:"), caption
    out = run_cell(page, "#look", "stay_id")
    assert "stay_id" in out
    assert "birth_id" in out                            # both tables shown
    # The note under the cell says what to notice
    assert "every hospital stay has a" in page.locator("main").text_content().replace("\n", " ")
    # Step 1 still runs on its own (it loads its own tables)
    page.reload()
    wait_for_webr(page, "#step1")
    out = run_cell(page, "#step1", "2025")
    assert "A tibble: 2" in out


def _code_and_comment(line):
    code, _, comment = line.partition("#")
    return code, comment


def test_level1_comments_keep_checks(page, site_url):
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    cells = [page.locator(f"{c} .cm-content").inner_text() for c in ("#look", "#step1", "#step2")]
    cells += page.locator(".solution pre, .callout-tip pre").all_text_contents()
    for verb, label in VERBS.items():
        pat = re.compile(re.escape(verb) if verb == "|>" else r"(?<![\w.])" + re.escape(verb) + r"\(")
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
    # The commented scaffold still grades: right fill correct, a wrong one not
    code = page.locator("#step2 .cm-content").inner_text()
    assert code.count("#") >= 2
    set_code(page, "#step2", code.replace("___", "stay_id"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade.alert-success").wait_for(timeout=RUN_MS)
    set_code(page, "#step2", code.replace("___", "birth_id"))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.locator("#step2 .exercise-grade", has_text="Not quite").wait_for(timeout=RUN_MS)
    assert page.locator("#step2 .exercise-grade.alert-success").count() == 0


def test_level1_is_na_comment_hides_blank(page, site_url):
    page.goto(site_url + LEVEL)
    page.locator("#step2 .cm-content").wait_for(timeout=WEBR_READY_MS)
    code = page.locator("#step2 .cm-content").inner_text()
    comments = [_code_and_comment(ln)[1] for ln in code.splitlines() if "#" in ln]
    assert any("is.na()" in c for c in comments), code
    assert not any("stay_id" in c for c in comments), comments


def test_level1_code_fits_presenter_editor(page, site_url):
    """Comments keep the lines short: no editor scrolls sideways at 1280 px
    in Presenter view."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + LEVEL)
    wait_for_webr(page, "#step2")
    widths = page.evaluate("""Array.from(document.querySelectorAll('.cm-scroller'))
      .map(n => [n.closest('[id]') && n.closest('[id]').id, n.scrollWidth, n.clientWidth])""")
    assert widths
    for cell, sw, cw in widths:
        assert sw <= cw, (cell, sw, cw)


def test_level1_where_and_skip(page, site_url):
    page.goto(site_url + LEVEL)
    printed, percent = solve_step2(page)
    report = page.locator(".um-report")
    where = report.locator(".um-where")
    assert where.count() == 1 and where.is_hidden()
    wrong = [str(v) for v in range(1, 10) if v != percent][:3]

    def submit(value):
        page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
        page.fill("#um-report-1", value)
        page.locator("#um-report-1").press("Enter")
        page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")

    submit(wrong[0])
    assert where.is_hidden()
    submit(wrong[1])
    assert where.is_visible()
    assert " ".join(where.inner_text().split()) == WHERE
    assert page.locator(".um-skip").count() == 0 or not page.locator(".um-skip").is_visible()
    submit(wrong[2])
    page.locator(".um-skip").click()
    scene = page.locator('.um-on-solve[data-level="1"]')
    expect(scene).to_be_visible()
    answers = page.locator('.um-answer')
    assert answers.count() >= 1
    for a in answers.all():
        assert a.inner_text() == "(skipped)"
    text = page.locator("body").inner_text()
    assert f"{percent}%" not in text
    assert "(skipped)%" not in text                     # the span is not glued to a unit
    for part in (scene, page.locator(".um-board"), page.locator(".um-hud")):
        assert not re.search(rf"(?<![\d.,]){percent}(?![\d.,])", part.inner_text()), part
    assert page.locator(".um-report.is-solved").count() == 0


# ------------------------------------------------ teaching picture: flow ----
FLOW_SEL = '.um-on-solve[data-level="1"] .um-flow'


def test_level1_flow_hidden_before_solve(page, site_url):
    """The births bar sketch belongs to the solved scene: with nothing solved
    it is on the page and not shown."""
    page.goto(site_url + LEVEL)
    page.locator(".um-hud").wait_for()
    flow = page.locator(FLOW_SEL)
    assert flow.count() == 1
    assert page.locator(".um-flow").count() == 1
    expect(flow).to_be_hidden()


@pytest.mark.parametrize("how", ["solved", "skipped"])
def test_level1_flow_shown_after_solve_or_skip(page, site_url, how):
    inject(page, [1] if how == "solved" else [], skipped=() if how == "solved" else (1,))
    page.goto(site_url + LEVEL)
    flow = page.locator(FLOW_SEL + ".is-ready")
    expect(flow).to_be_visible()
    assert flow.locator(".um-flow-year").all_inner_texts() == ["2024", "2025"]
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
    # It comes before the Silent failures lesson it illustrates
    assert page.evaluate("""() => { const f = document.querySelector('.um-flow'), l = document.querySelector('.um-on-solve .um-lesson');
      return !!(f.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
    assert "no error said so" in take
    assert " ".join(take.split()).startswith(
        "The point: The births in the striped part weren’t linked. The mothers didn’t get healthier: ")
    assert "striped births" not in take


@pytest.mark.parametrize("width,pres", [(400, False), (400, True), (1280, False), (1280, True)])
def test_level1_flow_draft_smm_segment_is_narrower(browser, site_url, width, pres):
    """The sketch's sentence says a smaller share of births had SMM found in
    the draft year: its amber segment is drawn clearly narrower than 2024's
    at a phone width and in Presenter view."""
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    try:
        page = ctx.new_page()
        if pres:
            page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
        inject(page, [1])
        page.goto(site_url + LEVEL)
        flow = page.locator(FLOW_SEL + ".is-ready")
        flow.scroll_into_view_if_needed()
        expect(flow).to_be_visible()
        assert page.evaluate("document.documentElement.classList.contains('um-presenter')") == pres
        segs = check_draft_smm_is_narrower(flow)
        assert len(segs) == 2
        if width == 400:
            assert not any(seg["label"] for seg in segs), segs
    finally:
        ctx.close()


def test_level1_flow_fits_400(browser, site_url):
    ctx = browser.new_context(viewport={"width": 400, "height": 900})
    try:
        page = ctx.new_page()
        inject(page, [1])
        page.goto(site_url + LEVEL)
        flow = page.locator(FLOW_SEL + ".is-ready")
        flow.scroll_into_view_if_needed()
        expect(flow).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        box = flow.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 400.5, box
    finally:
        ctx.close()
