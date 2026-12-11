"""Section-jump keys (N / P) and buttons, active only in Presenter view."""
import pytest

FIXTURE = "/tests/fixtures/engine.html"
# Every Presenter stop on the fixture, in order: the first dialogue of each run
# of dialogues (#d1; #d2 follows it directly), the dialogue with a question
# (#dq), headings, the report box and the board. #dq-bad's question is left
# out (malformed), and it follows #dq directly, so it is no stop.
SECTIONS = [".um-hud", "#d1", "#h-a", "#dq", ".um-report", "#h-b", ".um-board"]

ACTIVE_JS = """sel => document.activeElement === document.querySelector(sel)"""


def presenter_page(page, base_url, size=(1280, 720)):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")


def focused(page, sel):
    return page.evaluate(ACTIVE_JS, sel)


def test_every_section_in_order(page, base_url):
    """N from the first stop visits SECTIONS in order, then P walks back."""
    presenter_page(page, base_url)
    page.evaluate("document.activeElement.blur()")
    for _ in range(len(SECTIONS) + 2):
        page.keyboard.press("p")
    assert focused(page, SECTIONS[0])
    for sel in SECTIONS[1:]:
        page.keyboard.press("n")
        assert focused(page, sel), sel
    page.keyboard.press("n")
    assert focused(page, SECTIONS[-1])
    for sel in reversed(SECTIONS[:-1]):
        page.keyboard.press("p")
        assert focused(page, sel), sel


def test_solved_scene_dialogue_becomes_a_stop(page, base_url):
    """A hidden on-solve dialogue is no stop; once the scene shows, it is."""
    presenter_page(page, base_url)
    page.evaluate("document.activeElement.blur()")
    for _ in range(len(SECTIONS) + 2):
        page.keyboard.press("n")
    assert focused(page, ".um-board")
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()
    page.evaluate("document.activeElement.blur()")
    for _ in range(len(SECTIONS) + 2):
        page.keyboard.press("p")
    seen = []
    for _ in range(len(SECTIONS) + 2):
        page.keyboard.press("n")
        seen.append(page.evaluate("document.activeElement.id || document.activeElement.className"))
    assert "d3" in seen, seen


def test_keys_do_nothing_outside_presenter(page, base_url):
    page.goto(base_url + FIXTURE)
    assert not page.evaluate("document.documentElement.classList.contains('um-presenter')")
    page.evaluate("document.activeElement.blur()")
    for key in ("n", "N", "p"):
        page.keyboard.press(key)
    page.wait_for_timeout(300)
    assert page.evaluate("window.scrollY") == 0
    assert page.evaluate("document.activeElement === document.body")
    assert not page.locator(".um-section-nav").is_visible()


def test_n_and_p_step_through_sections(page, base_url):
    presenter_page(page, base_url)
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("n")
    assert focused(page, "#d1")                # the first dialogue of the opening run
    page.keyboard.press("N")
    assert focused(page, "#h-a")
    page.keyboard.press("n")
    assert focused(page, "#dq")                # the dialogue with a question
    page.keyboard.press("p")
    assert focused(page, "#h-a")
    # Focus moves without stealing the scroll; the scroll itself lands the
    # section near the top of the window.
    page.wait_for_function("Math.abs(document.querySelector('#h-a').getBoundingClientRect().top - 16) < 4")
    for _ in range(6):
        page.keyboard.press("n")
    assert focused(page, ".um-board")          # stops at the last section
    for _ in range(6):
        page.keyboard.press("p")
    assert focused(page, ".um-hud")            # and at the first


def test_modifier_keys_ignored(page, base_url):
    presenter_page(page, base_url)
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Control+n")
    page.keyboard.press("Alt+n")
    assert page.evaluate("document.activeElement === document.body")


def test_typing_n_in_report_input_does_not_jump(page, base_url):
    presenter_page(page, base_url)
    page.focus("#um-report-1")
    page.keyboard.type("np")
    assert focused(page, "#um-report-1")
    assert page.input_value("#um-report-1") == "np"


def test_keys_ignored_while_dialog_open(page, base_url):
    presenter_page(page, base_url)
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    dialog = page.locator("dialog.um-badge-dialog")
    dialog.wait_for()
    y = page.evaluate("window.scrollY")
    page.keyboard.press("n")
    page.wait_for_timeout(300)
    assert page.evaluate("document.activeElement.closest('dialog') !== null")
    assert page.evaluate("window.scrollY") == y


def test_section_buttons(page, base_url):
    presenter_page(page, base_url)
    nav = page.locator(".um-section-nav")
    assert nav.is_visible()
    nxt = nav.get_by_role("button", name="Next section")
    prv = nav.get_by_role("button", name="Previous section")
    assert nxt.count() == 1 and prv.count() == 1
    assert "Next" in nxt.inner_text() and "Prev" in prv.inner_text()
    nxt.click()
    assert focused(page, "#d1")
    nxt.click()
    assert focused(page, "#h-a")
    nxt.click()
    assert focused(page, "#dq")
    prv.click()
    assert focused(page, "#h-a")


def test_section_buttons_hidden_when_presenter_off(page, base_url):
    presenter_page(page, base_url)
    page.locator(".um-hud button", has_text="Presenter view").click()
    assert not page.locator(".um-section-nav").is_visible()
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("n")
    assert page.evaluate("document.activeElement === document.body")


def test_presenter_button_mentions_keys(page, base_url):
    page.goto(base_url + FIXTURE)
    title = page.locator(".um-presenter-btn").get_attribute("title")
    assert title and "N" in title and "P" in title


def test_reduced_motion_jumps_instantly(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    presenter_page(page, base_url, size=(1280, 400))
    page.evaluate("document.activeElement.blur()")
    for sel in ("#d1", "#h-a", "#dq", ".um-report"):
        page.keyboard.press("n")
        assert focused(page, sel), sel
    # No smooth scroll: the report is already in place
    top = page.evaluate("document.querySelector('.um-report').getBoundingClientRect().top")
    assert abs(top - 16) < 4, top


def test_manual_scroll_after_jump_uses_scroll_position(page, base_url):
    """After a jump, scrolling by hand must win over the focused section."""
    presenter_page(page, base_url)
    # Room below the board, so it can scroll to the top like on a real level
    page.evaluate("document.body.style.paddingBottom = '100vh'")
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("n")
    assert focused(page, "#d1")
    page.wait_for_timeout(1700)        # let the jump's smooth scroll settle
    # The presenter scrolls to the case board with the mouse wheel
    page.evaluate("window.scrollTo({ top: document.querySelector('.um-board').getBoundingClientRect().top"
                  " + window.scrollY - 16, behavior: 'instant' })")
    page.wait_for_timeout(100)
    page.keyboard.press("p")
    assert focused(page, "#h-b")       # the heading just above the board
    page.wait_for_timeout(1700)
    page.keyboard.press("n")
    assert focused(page, ".um-board")


HUD_ITEMS_JS = """Array.from(document.querySelectorAll(
    '.um-hud > .um-hud-title, .um-hud > .um-hud-item:not(.um-hud-warn), .um-hud-actions .um-btn'))
  .map(n => { const r = n.getBoundingClientRect(); return [r.top, r.bottom]; })"""


@pytest.mark.parametrize("path", ["/levels/level-5.html", "/ending.html"])
def test_hud_full_progress_two_rows(page, site_url, path):
    """Review Focus 5: with every level and the bonus solved, the Presenter
    HUD is two rows at 1280 px: the first (title, Level 5/5, Badges 6, both
    buttons) and the level menu under it. It still wraps without overflow at
    400 px."""
    from progress_state import inject
    page.set_viewport_size({"width": 1280, "height": 800})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    inject(page, [1, 2, 3, 4, 5], bonus=True)
    page.goto(site_url + path)
    hud = page.locator(".um-hud")
    hud.locator(".um-presenter-btn").wait_for()
    assert "Badges 6" in hud.inner_text()
    tops = page.evaluate(HUD_ITEMS_JS)
    assert len(tops) == 5      # title, level, badges and the two buttons
    lo = max(t for t, _ in tops)
    hi = min(b for _, b in tops)
    assert lo < hi, tops
    # The level menu (seven links) is one row of its own, directly under that row
    menu = page.evaluate("""Array.from(document.querySelectorAll('.um-hud nav.um-levelmenu a'))
      .map(n => { const r = n.getBoundingClientRect(); return [r.top, r.bottom]; })""")
    assert len(menu) == 7
    assert max(t for t, _ in menu) < min(b for _, b in menu), menu
    assert max(b for _, b in tops) <= min(t for t, _ in menu), (tops, menu)

    page.set_viewport_size({"width": 400, "height": 800})
    page.wait_for_timeout(100)
    assert hud.evaluate("n => n.scrollWidth <= n.clientWidth")


def test_briefing_fits_presenter_screen(page, site_url):
    """Level 1's case briefing is talked through on stage: in Presenter view at
    1280x720 with the glossary collapsed it is about one screen, and N from
    the top lands on its heading."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + "/levels/level-1.html")
    page.locator(".um-hud .um-presenter-btn").wait_for()
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")
    assert not page.locator(".um-glossary .callout-collapse").is_visible()
    height = page.locator(".um-briefing").evaluate("n => n.getBoundingClientRect().height")
    assert height <= 800, height
    page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
    page.keyboard.press("n")
    assert page.evaluate("document.activeElement === document.querySelector('.um-briefing h2')")
    assert "Case briefing" in page.evaluate("document.activeElement.textContent")


# A readable name for the focused Presenter stop
STOP_JS = """() => {
  const a = document.activeElement;
  if (a.matches('.um-hud')) return 'HUD';
  if (a.matches('h1, h2')) return 'h2: ' + a.textContent.trim();
  if (a.matches('.um-sofar')) return 'story so far';
  if (a.matches('.um-dialogue')) return 'dialogue: ' + a.getAttribute('data-speaker') +
    (a.querySelector('.um-ask-panel') ? ' (question)' : '');
  if (a.matches('.um-report')) return 'report';
  if (a.matches('.um-board')) return 'board';
  return a.tagName;
}"""
MARK_JS = """() => { const a = document.activeElement;
  if (a.dataset.umSeen) return false; a.dataset.umSeen = '1'; return true; }"""


def presenter_site(page, site_url, path, reduce=True):
    page.set_viewport_size({"width": 1280, "height": 720})
    if reduce:
        page.emulate_media(reduced_motion="reduce")   # instant jumps: fast and exact
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(site_url + path)
    page.locator(".um-hud .um-presenter-btn").wait_for()


def all_stops(page):
    """Every Presenter stop, first to last, as STOP_JS names them."""
    page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
    for _ in range(3):
        page.keyboard.press("p")
    stops = []
    for _ in range(80):
        if not page.evaluate(MARK_JS):
            break
        stops.append(page.evaluate(STOP_JS))
        page.keyboard.press("n")
    return stops


def after(stops, name):
    return stops[stops.index(name) + 1]


@pytest.mark.parametrize("level,dialogue_stops", [(1, 2), (2, 2), (3, 2), (4, 2), (5, 2)])
def test_level_stops_include_story_and_dialogues(page, site_url, level, dialogue_stops):
    """Presenter view stops at the story so far and at the first dialogue of
    each run (plus any dialogue with a question), never at every dialogue."""
    presenter_site(page, site_url, f"/levels/level-{level}.html")
    stops = all_stops(page)
    assert stops[0] == "HUD", stops
    assert stops[-1] == "board", stops
    assert "report" in stops, stops
    dialogues = [s for s in stops if s.startswith("dialogue: ")]
    assert len(dialogues) == dialogue_stops, stops
    assert sum(1 for s in dialogues if s.endswith("(question)")) == 1, stops
    if level > 1:
        assert stops[1] == "story so far", stops
    assert len(stops) == len(set(stops)), stops
    assert len(stops) <= 16, stops


def test_level1_stops_open_on_dialogue(page, site_url):
    """N from "Case briefing" lands on Brian's opening line, and the next stop
    is Linda's dialogue with the question."""
    presenter_site(page, site_url, "/levels/level-1.html")
    stops = all_stops(page)
    assert after(stops, "h2: Case briefing") == "dialogue: brian", stops
    assert after(stops, "dialogue: brian") == "dialogue: linda (question)", stops
    assert after(stops, "dialogue: linda (question)") == "h2: Case file 01: the script", stops


def test_level2_stops(page, site_url):
    presenter_site(page, site_url, "/levels/level-2.html")
    stops = all_stops(page)
    assert after(stops, "story so far") == "dialogue: robert", stops
    step4 = "h2: Step 4: What do these hospitals have in common?"
    assert after(stops, step4) == "dialogue: linda (question)", stops
    assert after(stops, "dialogue: linda (question)") == "report", stops


def test_level3_stops(page, site_url):
    presenter_site(page, site_url, "/levels/level-3.html")
    stops = all_stops(page)
    assert after(stops, "story so far") == "dialogue: brian", stops
    assert after(stops, "h2: Step 1: Pull up both records") == "dialogue: robert (question)", stops
    assert after(stops, "dialogue: robert (question)") == "h2: Step 2: How many keys changed?", stops


@pytest.mark.parametrize("level", [1, 2, 3, 4, 5])
def test_question_stop_shows_choices(page, site_url, level):
    """Stepping to the question's dialogue puts it near the top of the
    window; clicking through its lines, the choices show in the viewport at
    1280x720 in Presenter view (smooth scroll, as on stage)."""
    presenter_site(page, site_url, f"/levels/level-{level}.html", reduce=False)
    # On stage webR is long ready: wait for the editors, which change the layout
    page.locator(".exercise-editor-btn-run-code:not(.disabled)").first.wait_for(timeout=120_000)
    page.wait_for_timeout(500)
    page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
    for _ in range(40):
        page.keyboard.press("n")
        page.wait_for_timeout(50)
        if page.evaluate("!!document.activeElement.querySelector('.um-ask-panel')"):
            break
    box = page.locator(".um-dialogue:has(.um-ask-panel)")
    assert page.evaluate("!!document.activeElement.querySelector('.um-ask-panel')")
    # Let the smooth scroll finish. CodeMirror sizes editor lines as they come
    # into view, which can nudge the page a little after the jump, so allow
    # anything in the top 30% of the window (where the engine counts a
    # section as current).
    page.wait_for_timeout(1500)
    top = page.evaluate("document.activeElement.getBoundingClientRect().top")
    assert 0 <= top <= 0.3 * 720, (level, top)
    nxt = box.locator(".um-dialogue-nav .um-btn")
    for _ in range(10):
        if box.locator(".um-ask-choices").is_visible():
            break
        nxt.click()
    choices = box.locator(".um-ask-opt")
    assert choices.count() == 3
    # The newest line fades in; wait for the panel to settle
    page.wait_for_function("""() => { const o = document.querySelectorAll('.um-dialogue .um-ask-opt');
      const r = o[o.length - 1].getBoundingClientRect(); return r.bottom <= innerHeight && r.top >= 0; }""",
                           timeout=3000)
    height = page.evaluate("window.innerHeight")
    for i in range(3):
        r = choices.nth(i).bounding_box()
        assert r["y"] >= 0 and r["y"] + r["height"] <= height, (level, i, r, height)
