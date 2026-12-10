"""Ending page and the "Going further" notes, tested against the rendered site."""
import pytest
from playwright.sync_api import expect

from progress_state import inject

ENDING = "/ending.html"
FOOTER = "All data, places, organizations and people in this game are fictional and synthetic."
LESSONS = ["Silent failures", "anti_join is a diagnostic tool", "Read your keys",
           "Make joins assert", "Correcting a number before it's published"]


def test_ending_partial(page, site_url):
    inject(page, [1, 2])
    page.goto(site_url + ENDING)
    status = page.locator(".um-ending-status")
    status.wait_for()
    assert status.inner_text().strip() == "Solve all five levels to close the case. You've solved 2."
    # The HUD has no level on this page, so it doesn't claim one
    hud = page.locator(".um-hud")
    hud.locator(".um-presenter-btn").wait_for()
    assert "Level 1/5" not in hud.inner_text()


def test_ending_partial_none_solved(page, site_url):
    page.goto(site_url + ENDING)
    status = page.locator(".um-ending-status")
    status.wait_for()
    assert status.inner_text().strip().endswith("You've solved 0.")


def test_ending_complete(page, site_url):
    inject(page, [1, 2, 3, 4, 5])
    page.goto(site_url + ENDING)
    page.locator(".um-board .um-note").first.wait_for()
    assert not page.locator(".um-ending-status").is_visible()
    open_notes = page.locator(".um-board .um-note:not(.is-struck)")
    assert open_notes.count() == 1
    assert "The linkage broke" in open_notes.inner_text()
    assert page.locator(".um-board .um-note.is-struck").count() == 4
    assert page.locator(".um-board .um-card.is-open").count() == 5


def test_ending_content(page, site_url):
    inject(page, [1, 2, 3, 4, 5])     # the closing scene shows once the case is closed
    page.goto(site_url + ENDING)
    page.locator(".um-ending-closed").wait_for()
    assert page.locator("h1").first.inner_text().strip() == "Closing the case"
    assert page.locator(".subtitle").inner_text().strip() == "Where the case stands, and where to go next."
    # Pandoc turns straight apostrophes into curly ones
    text = page.locator("main").inner_text().replace("\u2019", "'")
    for title in LESSONS:
        assert title in text, title
    for speaker in ("Dr. Linda Jackson", "Robert Nguyen", "Brian Walker"):
        assert speaker in text, speaker
    # Credits
    assert "Atkinson Hyperlegible" in text and "Jersey 10" in text and "Open Font License" in text
    assert "quarto-live" in text and "MIT" in text and "webR" in text
    assert "GNU General Public License" in text
    for pkg in ("dplyr", "stringr", "ggplot2"):
        assert pkg in text, pkg
    # The pipeline's next check, so the lesson doesn't overclaim
    assert "each year and each hospital" in text
    # Where this leads
    assert "difference-in-differences" in text and "survival" in text
    assert "starts with checking the linkage" in text
    # Play again, disclaimer, footer
    assert "Reset" in text
    assert "synthetic" in text.lower()
    assert FOOTER in page.locator("footer").inner_text()
    back = page.get_by_role("link", name="Back to the title page")
    # Quarto writes a link to the site's index page as "./"
    assert back.evaluate("a => a.href") in (site_url + "/", site_url + "/index.html")


@pytest.mark.parametrize("level,title", [
    (2, "Going further: did the bundle work?"),
    (5, "Going further: time to readmission"),
])
def test_going_further_callout(page, site_url, level, title):
    inject(page, [level])
    page.goto(site_url + f"/levels/level-{level}.html")
    box = page.locator(".callout.um-further")
    assert box.count() == 1
    # Revealed with the level's on-solve scene, after the field lesson
    assert box.evaluate("n => !!n.closest('.um-on-solve')")
    assert box.evaluate("""n => {
      const lesson = n.closest('.um-on-solve').querySelector('.um-lesson');
      return !!(lesson.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
    header = box.locator(".callout-header")
    header.wait_for()
    assert title in header.inner_text()
    body = box.locator(".callout-collapse")
    assert not body.is_visible()
    assert header.get_attribute("aria-expanded") == "false"
    # Keyboard: the header is a focusable button that Enter opens
    assert header.get_attribute("role") == "button"
    header.focus()
    page.keyboard.press("Enter")
    body.wait_for(state="visible")
    assert header.get_attribute("aria-expanded") == "true"
    # Plain notes: no code
    assert box.locator("pre, .cell, .exercise-cell").count() == 0


def test_level2_further_methods_match_ending(page, site_url):
    """Level 2's note and the ending describe the two designs the same way: a
    difference-in-differences compares bundle and non-bundle hospitals; an
    interrupted time series follows the trend before and after launch."""
    inject(page, [2])
    page.goto(site_url + "/levels/level-2.html")
    box = page.locator(".callout.um-further")
    box.locator(".callout-header").click()
    text = " ".join(box.locator(".callout-collapse").inner_text().split())
    assert "compares bundle and non-bundle hospitals before and after launch (difference-in-differences)" in text, text
    assert "follows the trend before and after launch (an interrupted time series)" in text, text
    assert "measured differences in patient risk" in text, text


ALWAYS = ["Where this leads", "Play again", "Credits", "About the data"]


def test_ending_open_with_skipped(page, site_url):
    """Levels 1-4 solved and 5 skipped: the case stays open. The status line
    links back to Level 5's report box, and the closing scene is hidden."""
    inject(page, [1, 2, 3, 4], skipped=(5,))
    page.goto(site_url + ENDING)
    status = page.locator(".um-ending-status")
    expect(status).to_be_visible()
    assert status.inner_text().startswith("Solve all five levels to close the case. You've solved 4.")
    link = status.get_by_role("link", name="Level 5: Report to the Director (skipped)")
    expect(link).to_be_visible()
    assert link.evaluate("a => a.href") == site_url + "/levels/level-5.html#um-report-5"
    closed = page.locator(".um-ending-closed")
    assert closed.count() == 1
    expect(closed).to_be_hidden()
    for d in page.locator(".um-dialogue").all():
        assert d.is_hidden()
    text = page.locator("main").inner_text()
    assert "one theory is left standing" not in text
    # Nothing visible says the case is closed: not the title, not the subtitle
    visible = " ".join(page.locator("body").inner_text().split()).lower()
    for claim in ("case closes", "case is closed", "case closed", "what you learned"):
        assert claim not in visible, claim
    assert "corrected 2025 SMM" not in text and "What you learned" not in text
    for head in ALWAYS:
        assert head in text, head


def test_ending_closed_when_all_solved(page, site_url):
    inject(page, [1, 2, 3, 4, 5])
    page.goto(site_url + ENDING)
    closed = page.locator(".um-ending-closed")
    expect(closed).to_be_visible()
    expect(page.locator(".um-ending-status")).to_be_hidden()
    dialogues = page.locator(".um-dialogue")
    assert dialogues.count() == 3
    for d in dialogues.all():
        assert d.is_visible()
    text = page.locator("main").inner_text()
    assert "one theory is left standing" in text
    assert "corrected 2025 SMM" in text
    assert "What you learned" in closed.inner_text()
    # The closing scene: from the opening sentence through "What you learned",
    # with the case board inside; the rest of the page stays outside it
    for head in ALWAYS:
        assert head not in closed.inner_text(), head
        assert head in text, head
    assert closed.locator(".um-board").count() == 1
    assert closed.locator(".um-dialogue").count() == 3


def test_ending_closed_shown_without_js(browser, site_url):
    """Without JavaScript, the closing scene still reads top to bottom."""
    ctx = browser.new_context(java_script_enabled=False)
    try:
        pg = ctx.new_page()
        pg.goto(site_url + ENDING)
        assert pg.locator(".um-ending-closed").is_visible()
        assert "corrected 2025 SMM" in pg.locator(".um-ending-closed").inner_text()
    finally:
        ctx.close()


def test_skipped_link_lands_on_report_box(page, site_url):
    """With Level 3 skipped, the ending's link opens Level 3 on its report
    box (head and question in view), not at the top of the page."""
    page.set_viewport_size({"width": 1280, "height": 720})
    inject(page, [1, 2], skipped=(3,))
    page.goto(site_url + ENDING)
    page.locator(".um-ending-status").get_by_role("link", name="Level 3: Inspect the Keys (skipped)").click()
    page.wait_for_url("**/levels/level-3.html#um-report-3")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)        # any smooth scroll has finished
    box = page.locator(".um-report").first
    for sel in (".um-report-head", ".um-report-label", "#um-report-3"):
        r = page.locator(sel).first.bounding_box()
        assert r["y"] >= 0 and r["y"] + r["height"] <= 720, (sel, r)
    assert box.evaluate("b => b.classList.contains('is-skipped')")
    assert page.evaluate("document.activeElement.id") == "um-report-3"


def test_ending_thanks_picture(page, site_url):
    """The closing picture and its line are the last content, solved or not."""
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(site_url + ENDING)
    art = page.locator(".um-thanks .um-thanks-art .um-sprite")
    art.wait_for()
    assert art.get_attribute("viewBox") == "0 0 216 132"
    assert art.get_attribute("aria-label").startswith("Thank you!")
    box = art.bounding_box()
    assert abs(box["width"] / box["height"] - 216 / 132) < 0.02 and box["width"] <= 648
    lines = [t.strip() for t in page.locator(".um-thanks p").all_inner_texts()]
    assert lines == ["Better data, healthier mothers and babies.",
                     "MCH R User Group co-leads: Dawn Amos and Jason Geslois",
                     "Game created by Jason Geslois, with assistance from Claude, an AI assistant by Anthropic"]
    # Tagline, then the picture, then the credit lines
    assert page.evaluate("""() => [...document.querySelector('.um-thanks').children]
        .map(n => n.tagName === 'P' ? 'p' : n.className)""") == ["p", "um-thanks-art", "p", "p"]
    # After "About the data", before the previous / next row
    assert page.evaluate("""() => { const t = document.querySelector('.um-thanks'),
        n = document.querySelector('.um-prevnext');
        return !!(t.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
