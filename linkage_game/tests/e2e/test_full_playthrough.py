"""The whole game, played in order in one browser, against the rendered site.

One browser context solves Levels 1 to 5 the way a learner would, then checks
the ending's case board, that progress survives a reload, and that the HUD's
Reset clears it. No answer value is written here: each one is read from the
learner's own cell output at runtime.

Like the level tests, this downloads webR and its packages, so it needs
network access. It takes several minutes.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

WEBR_READY_MS = 120_000   # first load downloads webR, dplyr and stringr
RUN_MS = 60_000
STORE_KEY = "um:the-unmatched:v1"


def wait_for_webr(page, cell):
    """webR is ready once the cell's Run Code button is enabled."""
    page.locator(f"{cell} .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)


def set_code(page, cell, code):
    """Replace a cell's code the way a learner would: select all, then type."""
    page.locator(f"{cell} .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)


def fill_and_grade(page, cell, values):
    """Fill the cell's ___ blanks in order, run it, and wait for "Correct"."""
    # Read from the editor's document (the editor draws only the lines near
    # the window). cmView is a CodeMirror internal: if a quarto-live update
    # changes it, this fails loudly
    code = page.locator(f"{cell} .cm-content").evaluate("n => n.cmView.view.state.doc.toString()")
    assert code.count("___") == len(values), code
    for v in values:
        code = code.replace("___", v, 1)
    set_code(page, cell, code)
    page.locator(f"{cell} .exercise-editor-btn-run-code").click()
    graded = page.locator(f"{cell} .exercise-grade.alert-success")
    graded.wait_for(timeout=RUN_MS)
    assert "Correct" in graded.inner_text()


def output(page, cell, has_text):
    return page.locator(f"{cell} .exercise-cell-output", has_text=has_text).first.inner_text()


def whole(text):
    """Round a printed number half up to a whole number."""
    return int(Decimal(text).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def report(page, level, answer, badge):
    page.fill(f"#um-report-{level}", answer)
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    assert badge in dialog.inner_text()
    dialog.locator("button").click()
    page.locator(f'.um-report[data-level="{level}"].is-solved').wait_for()


def play_level1(page, site_url):
    page.goto(site_url + "/levels/level-1.html")
    wait_for_webr(page, "#step2")
    fill_and_grade(page, "#step2", ["stay_id"])
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", output(page, "#step2", "2025"))
    assert m
    percent = whole(Decimal(m.group(1)) * 100)
    report(page, 1, f"{percent}%", "Join Inspector")
    return f"{percent}%"


def play_level2(page, site_url):
    page.goto(site_url + "/levels/level-2.html")
    wait_for_webr(page, "#step2")
    fill_and_grade(page, "#step2", ["facility_id"])
    rows = re.findall(r"^\s*\d+\s+(H\d\d)\s+(\d+)\s*$", output(page, "#step2", "facility_id"), re.M)
    ids = [fid for fid, _ in rows[:4]]
    assert len(ids) == 4
    report(page, 2, ", ".join(ids), "Leftover Hunter")
    return ids


def play_level3(page, site_url):
    page.goto(site_url + "/levels/level-3.html")
    wait_for_webr(page, "#step2")
    fill_and_grade(page, "#step2", ["mother_dob"])
    rows = re.findall(r"^\s*1\s+(\d+)\s*$", output(page, "#step2", "n_mmdd"), re.M)
    assert len(rows) == 1
    report(page, 3, rows[0], "Key Reader")
    return rows[0]


def play_level4(page, site_url):
    page.goto(site_url + "/levels/level-4.html")
    wait_for_webr(page, "#step1")
    fill_and_grade(page, "#step1", ["%m/%d/%Y"])
    fill_and_grade(page, "#step5", ["delivery", "stay_id"])
    m = re.search(r"\b2025\s+(0\.\d+|1)\b", output(page, "#step5", "2025"))
    assert m
    percent = whole(Decimal(m.group(1)) * 100)
    report(page, 4, f"{percent}%", "Link Smith")
    return f"{percent}%"


def play_level5(page, site_url):
    page.goto(site_url + "/levels/level-5.html")
    wait_for_webr(page, "#step1")
    fill_and_grade(page, "#step1", ["delivery", "0.9"])
    m = re.search(r"\b2025\s+(\d+(?:\.\d+)?)", output(page, "#step1", "2025"))
    assert m
    rate = whole(m.group(1))
    report(page, 5, str(rate), "Defensible Number")
    return str(rate)


def check_full_board(page):
    page.locator(".um-board .um-card.is-open").first.wait_for()
    assert not page.locator(".um-ending-status").is_visible()
    open_notes = page.locator(".um-board .um-note:not(.is-struck)")
    assert open_notes.count() == 1
    assert "The linkage broke" in open_notes.inner_text()
    assert page.locator(".um-board .um-note.is-struck").count() == 4
    assert page.locator(".um-board .um-card.is-open").count() == 5
    hud = page.locator(".um-hud")
    assert hud.locator(".um-pip.is-on").count() == 5
    assert "Evidence: 5 of 5 found" in hud.inner_text()


def test_full_playthrough(page, site_url):
    page.set_default_timeout(10_000)
    answers = {
        1: play_level1(page, site_url),
        2: play_level2(page, site_url),
        3: play_level3(page, site_url),
        4: play_level4(page, site_url),
        5: play_level5(page, site_url),
    }

    # The ending shows the full board, each card with the learner's evidence
    page.goto(site_url + "/ending.html")
    check_full_board(page)
    board = page.locator(".um-board").inner_text()
    for level in (1, 3, 4, 5):
        assert answers[level] in board, (level, board)

    # Everything persists after a reload, here and on the level pages
    page.reload()
    check_full_board(page)
    for level in range(1, 6):
        page.goto(site_url + f"/levels/level-{level}.html")
        assert page.locator(f'.um-report[data-level="{level}"].is-solved').count() == 1, level
        assert page.locator(f'.um-on-solve[data-level="{level}"]').is_visible(), level
    # Level 2's map marks are filled from the saved answer
    page.goto(site_url + "/levels/level-2.html")
    marks = page.locator(".um-map .um-map-mark")
    marks.first.wait_for()
    assert sorted(marks.evaluate_all("ms => ms.map(m => m.dataset.site)")) == sorted(answers[2])

    # The HUD's Reset clears it all, after the learner confirms
    page.goto(site_url + "/ending.html")
    page.once("dialog", lambda d: d.accept())
    with page.expect_navigation():
        page.locator(".um-hud button", has_text="Reset").click()
    status = page.locator(".um-ending-status")
    status.wait_for()
    assert status.inner_text().strip().endswith("You've solved 0.")
    assert page.locator(".um-hud .um-pip.is-on").count() == 0
    assert page.locator(".um-board .um-card.is-open").count() == 0
    saved = page.evaluate(f"() => JSON.parse(localStorage.getItem('{STORE_KEY}'))")
    assert saved["levels"] == {} and saved["bonus"] == {}
    page.goto(site_url + "/levels/level-1.html")
    assert page.locator(".um-report.is-solved").count() == 0
    assert not page.locator('.um-on-solve[data-level="1"]').is_visible()


def skip_level3(page, site_url):
    """Run Level 3's Step 2, then report three wrong numbers and skip.
    Returns the real count, read from the learner's own output."""
    page.goto(site_url + "/levels/level-3.html")
    wait_for_webr(page, "#step2")
    fill_and_grade(page, "#step2", ["mother_dob"])
    rows = re.findall(r"^\s*1\s+(\d+)\s*$", output(page, "#step2", "n_mmdd"), re.M)
    assert len(rows) == 1
    wrong = [str(v) for v in range(1, 10) if str(v) != rows[0]][:3]
    for value in wrong:
        page.evaluate("document.querySelector('.um-report .um-feedback').textContent = ''")
        page.fill("#um-report-3", value)
        page.locator("#um-report-3").press("Enter")
        page.wait_for_function("document.querySelector('.um-report .um-feedback').textContent !== ''")
    page.locator(".um-skip").click()
    page.locator('.um-on-solve[data-level="3"]').wait_for(state="visible")
    assert page.locator('.um-report[data-level="3"].is-solved').count() == 0
    return rows[0]


def test_playthrough_with_one_skip(page, site_url):
    """Levels 1-5 in order, skipping Level 3 after three wrong tries: the
    ending stays open and names Level 3. Going back and solving it closes
    the case with five badges."""
    page.set_default_timeout(10_000)
    play_level1(page, site_url)
    play_level2(page, site_url)
    count = skip_level3(page, site_url)
    play_level4(page, site_url)
    play_level5(page, site_url)

    page.goto(site_url + "/ending.html")
    status = page.locator(".um-ending-status")
    status.wait_for()
    assert "You've solved 4." in status.inner_text()
    links = status.locator("ul.um-ending-skipped li a")
    assert links.count() == 1
    assert links.inner_text().replace("’", "'") == "Level 3: Inspect the Keys (skipped)"
    assert page.locator(".um-ending-closed").is_hidden()
    assert page.locator(".um-hud .um-pip.is-on").count() == 4

    # Back to Level 3 by the ending's link, then the right answer earns the badge
    links.click()
    page.wait_for_url("**/levels/level-3.html#um-report-3")
    report(page, 3, count, "Key Reader")

    page.goto(site_url + "/ending.html")
    check_full_board(page)
    assert page.locator(".um-ending-closed").is_visible()
    assert page.locator(".um-ending-status").is_hidden()
    assert "Evidence: 5 of 5 found" in page.locator(".um-hud").inner_text()
