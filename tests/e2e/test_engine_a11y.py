"""Engine tests for screen-reader announcements, focus, button names and the
small public API (fixture page, no network)."""
FIXTURE = "/tests/fixtures/engine.html"


def test_dialogue_announces_only_new_line(page, base_url):
    page.goto(base_url + FIXTURE)
    log = page.locator("#d1 .um-dialogue-text")
    assert log.get_attribute("aria-live") is None          # visible log is not live
    live = page.locator("#d1 .um-dialogue-live")
    assert live.get_attribute("aria-live") == "polite"
    assert "visually-hidden" in live.get_attribute("class")
    assert live.text_content() == ""                       # nothing announced on load
    page.click("#d1 button:has-text('Next')")
    assert live.text_content().strip() == "Second line."
    assert "First line." not in live.text_content()
    assert "First line." in log.inner_text()               # the visible log keeps both


def test_on_solve_line_announced_with_answer(page, base_url):
    page.goto(base_url + FIXTURE)
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()
    assert page.locator("#d3 .um-dialogue-live").text_content().strip() == "Your answer was 42."


def test_done_keeps_focus_in_dialogue(page, base_url):
    page.goto(base_url + FIXTURE)
    btn = page.locator("#d1 .um-dialogue-nav button")
    btn.focus()
    page.keyboard.press("Enter")                           # Next -> last line
    assert btn.inner_text() == "Done"
    page.keyboard.press("Enter")                           # Done
    assert btn.is_hidden()
    assert page.evaluate("document.activeElement.tagName") != "BODY"
    assert page.evaluate("document.activeElement === document.getElementById('d1')")


def test_arrow_buttons_have_names(page, base_url):
    page.goto(base_url + FIXTURE)
    # The multi-line dialogues: #d1 and #dq (the question dialogue)
    assert page.get_by_role("button", name="Next line").count() == 2
    assert page.locator("#d1").get_by_role("button", name="Next line").count() == 1
    assert page.locator("#dq").get_by_role("button", name="Next line").count() == 1
    assert page.get_by_role("button", name="Report", exact=True).count() == 1
    page.click("#d1 button:has-text('Next')")
    assert page.locator("#d1 .um-dialogue-nav button").get_attribute("aria-label") is None


def test_board_titles_come_from_story(page, base_url):
    page.goto(base_url + FIXTURE)
    titles = page.evaluate("window.UM_BOARD_TITLES")
    assert isinstance(titles, list) and len(titles) == 5
    cards = page.locator("#board .um-card strong")
    assert [cards.nth(i).inner_text() for i in range(5)] == titles


def test_get_progress_is_read_only(page, base_url):
    page.goto(base_url + FIXTURE)
    assert page.evaluate("UM_GAME.getProgress()") == []
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()
    assert page.evaluate("UM_GAME.getProgress()") == [1]
    # Changing the returned list does not change the game
    assert page.evaluate("(() => { const p = UM_GAME.getProgress(); try { p.push(3); } catch (e) {} "
                         "return UM_GAME.getProgress(); })()") == [1]
    assert page.evaluate("Object.isFrozen(UM_GAME)")


def test_missing_circle_needle_warns_once(page, base_url):
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page.goto(base_url + FIXTURE)
    page.wait_for_timeout(100)
    hits = [w for w in warnings if "MISSING NEEDLE VIEWER" in w]
    assert len(hits) == 1, warnings
    assert not any("CASE FILE 01" in w for w in warnings)   # found needle: no warning


def test_linkage_observer_triggers_for_tall_blocks(page, base_url):
    page.add_init_script("""
      window.__ioOpts = [];
      const Real = window.IntersectionObserver;
      window.IntersectionObserver = function (cb, opts) { window.__ioOpts.push(opts || {}); return new Real(cb, opts); };
    """)
    page.goto(base_url + FIXTURE)
    opts = page.evaluate("window.__ioOpts")
    assert len(opts) == 1
    assert opts[0].get("threshold", 0) == 0
    assert opts[0].get("rootMargin", "").endswith("-20% 0px")
    # A block taller than the viewport still plays once it scrolls in
    page.evaluate("document.getElementById('linkage').style.minHeight = '4000px'")
    page.locator("#linkage").scroll_into_view_if_needed()
    page.wait_for_selector("#linkage:not(.is-armed)")
