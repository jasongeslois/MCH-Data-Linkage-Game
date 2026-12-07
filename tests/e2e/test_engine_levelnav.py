"""Engine tests for moving between levels: the level menu in the HUD (and the
title page's menu bar) and the previous / next level row (fixture page, no
network)."""
import json
from pathlib import Path

import pytest

from progress_state import STORE_KEY, inject, state

FIXTURE = "/tests/fixtures/engine.html"
TEXTS = ["Title", "1", "2", "3", "4", "5", "Ending"]
HREFS = ["index.html"] + [f"levels/level-{i}.html" for i in range(1, 6)] + ["ending.html"]
OPEN = [f"Level {i}, not solved yet" for i in range(1, 6)]


def menu(page, host=".um-hud"):
    return page.locator(f"{host} nav.um-levelmenu")


def names(page, host=".um-hud"):
    return menu(page, host).locator("a").evaluate_all("as => as.map(a => a.getAttribute('aria-label'))")


def current(page, host=".um-hud"):
    return menu(page, host).locator("a[aria-current]").evaluate_all(
        "as => as.map(a => [a.textContent.trim(), a.getAttribute('aria-current')])")


def solve(page):
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()


def test_menu_structure(page, base_url):
    page.goto(base_url + FIXTURE)
    nav = menu(page)
    assert nav.count() == 1
    assert nav.get_attribute("aria-label") == "Levels"
    assert page.get_by_role("navigation", name="Levels", exact=True).count() == 1
    links = nav.locator("a")
    assert links.evaluate_all("as => as.map(a => a.textContent.trim())") == TEXTS
    assert links.evaluate_all("as => as.map(a => a.getAttribute('href'))") == HREFS
    # The five numbered links are the progress squares; nothing in the menu is hidden
    assert nav.locator("a.um-pip").count() == 5
    assert nav.locator("[aria-hidden='true']").count() == 0
    assert nav.evaluate("n => n.closest('[aria-hidden]') === null")
    # Never gated: every link is a real, enabled link
    assert nav.locator("a[aria-disabled], a[tabindex='-1'], a:not([href])").count() == 0
    assert page.locator(".um-hud [role='link'], .um-hud a").count() == 7
    # A nav is block-level content: its holder is a div, not a span
    assert nav.evaluate("n => n.parentElement.tagName") == "DIV"
    assert page.locator("span nav").count() == 0
    # With nothing solved, the hidden progress text still says what it counts
    assert page.locator(".um-hud .visually-hidden").first.text_content() == "Evidence: 0 of 5 found"


def test_menu_names_and_current(page, base_url):
    page.goto(base_url + FIXTURE)
    assert names(page) == ["Title page"] + OPEN + ["Ending"]
    assert current(page) == [["1", "page"]]          # the fixture's HUD is Level 1's
    # Each link is found by its accessible name
    nav = menu(page)
    for name in ["Title page", "Level 4, not solved yet", "Ending"]:
        assert nav.get_by_role("link", name=name, exact=True).count() == 1


def test_menu_names_from_saved_progress(page, base_url):
    inject(page, [2, 5], skipped=(3,))
    page.goto(base_url + FIXTURE)
    assert names(page) == ["Title page", "Level 1, not solved yet", "Level 2, solved", "Level 3, skipped",
                           "Level 4, not solved yet", "Level 5, solved", "Ending"]
    cls = menu(page).locator("a.um-pip").evaluate_all(
        "as => as.map(a => [a.classList.contains('is-on'), a.classList.contains('is-skipped')])")
    assert cls == [[False, False], [True, False], [False, True], [False, False], [True, False]]
    assert page.locator(".um-hud .visually-hidden").first.text_content() == "Evidence: 2 of 5 found, 1 skipped"


def test_menu_updates_live_on_solve(page, base_url):
    page.goto(base_url + FIXTURE)
    page.evaluate("window.__l3 = document.querySelectorAll('.um-hud nav.um-levelmenu a')[3]")
    page.locator(".um-hud nav.um-levelmenu a").nth(3).focus()
    solve(page)
    assert names(page)[1] == "Level 1, solved"
    assert names(page)[2:6] == OPEN[1:]
    assert current(page) == [["1", "page"]]
    first = menu(page).locator("a.um-pip").first
    assert first.evaluate("a => a.classList.contains('is-on') && !a.classList.contains('is-skipped')")
    # The links are kept, not redrawn, so a focused link keeps focus through an update
    assert page.evaluate("window.__l3 === document.querySelectorAll('.um-hud nav.um-levelmenu a')[3]")
    assert page.evaluate("window.__l3.isConnected")


def test_menu_updates_live_on_skip_then_solve(page, base_url):
    page.goto(base_url + FIXTURE)
    for wrong in ("1", "2", "3"):
        page.fill("#um-report-1", wrong)
        page.click("button:has-text('Report')")
    page.click(".um-skip")
    assert names(page)[1] == "Level 1, skipped"
    first = menu(page).locator("a.um-pip").first
    assert first.evaluate("a => a.classList.contains('is-skipped') && !a.classList.contains('is-on')")
    solve(page)
    assert names(page)[1] == "Level 1, solved"


def test_menu_after_reset(page, base_url):
    inject_once = """try { if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1');
      localStorage.setItem('um:the-unmatched:v1', JSON.stringify({ levels: {
        1: { solved: true, answer: 'TEST', evidence: 'e', badge: 'b', at: 'x' },
        2: { skipped: true, at: 'x' } }, bonus: {}, asked: {} })); } } catch (e) {}"""
    page.add_init_script(inject_once)
    page.goto(base_url + FIXTURE)
    assert names(page)[1:3] == ["Level 1, solved", "Level 2, skipped"]
    page.on("dialog", lambda d: d.accept())
    with page.expect_navigation():
        page.locator(".um-hud button", has_text="Reset").click()
    menu(page).wait_for()
    assert names(page) == ["Title page"] + OPEN + ["Ending"]
    assert menu(page).locator("a.is-on, a.is-skipped").count() == 0


def test_menu_on_the_ending_hud(page, base_url):
    page.goto(base_url + FIXTURE + "?page=ending")
    assert menu(page).locator("a").evaluate_all("as => as.map(a => a.getAttribute('href'))") == HREFS
    assert current(page) == [["Ending", "page"]]
    assert names(page) == ["Title page"] + OPEN + ["Ending"]


def test_menu_bar_on_the_title_page(page, base_url):
    """The title page has no HUD: a bar that holds only the menu."""
    inject(page, [1], skipped=(2,))
    page.goto(base_url + FIXTURE + "?page=title")
    assert page.locator(".um-hud").count() == 0
    nav = menu(page, ".um-menubar")
    assert nav.count() == 1 and nav.get_attribute("aria-label") == "Levels"
    assert nav.locator("a").evaluate_all("as => as.map(a => a.textContent.trim())") == TEXTS
    assert current(page, ".um-menubar") == [["Title", "page"]]
    assert names(page, ".um-menubar")[1:3] == ["Level 1, solved", "Level 2, skipped"]
    # No progress controls here: those stay in the level HUD
    assert page.locator(".um-menubar button").count() == 0


BOXES_JS = """as => as.map(a => { const r = a.getBoundingClientRect();
  return { l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height }; })"""


@pytest.mark.parametrize("presenter", [False, True])
@pytest.mark.parametrize("width", [1280, 400])
def test_menu_target_size_and_spacing(page, base_url, width, presenter):
    """WCAG 2.2 target size: each link is at least 24 by 24 CSS px, and the
    links don't touch or overlap."""
    page.set_viewport_size({"width": width, "height": 800})
    if presenter:
        page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    boxes = menu(page).locator("a").evaluate_all(BOXES_JS)
    assert len(boxes) == 7
    for b in boxes:
        assert b["w"] >= 24 and b["h"] >= 24, b
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            apart_x = b["l"] - a["r"] >= 4 or a["l"] - b["r"] >= 4
            apart_y = b["t"] - a["b"] >= 4 or a["t"] - b["b"] >= 4
            assert apart_x or apart_y, (a, b)
    hud = page.locator(".um-hud")
    assert hud.evaluate("n => n.scrollWidth <= n.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def test_current_mark_and_states_do_not_rely_on_color(page, base_url):
    """The current page's link carries a ring the others lack; solved is a
    filled square, skipped a dashed outline, open a solid outline."""
    inject(page, [2], skipped=(3,))
    page.goto(base_url + FIXTURE)
    links = menu(page).locator("a.um-pip")
    shape = links.evaluate_all("""as => as.map(a => { const c = getComputedStyle(a);
      return { ring: c.boxShadow, border: c.borderTopStyle, bg: c.backgroundColor }; })""")
    cur, solved, skipped, opened = shape[0], shape[1], shape[2], shape[3]
    assert cur["ring"] != opened["ring"] and cur["ring"] != "none"
    assert cur["border"] == opened["border"]                 # same state look, plus the ring
    assert skipped["border"] == "dashed" and opened["border"] == "solid"
    assert solved["bg"] == "rgb(233, 162, 59)" and opened["bg"] != solved["bg"]
    page.goto(base_url + FIXTURE + "?page=ending")
    end = menu(page).locator("a").last
    title = menu(page).locator("a").first
    assert end.evaluate("a => getComputedStyle(a).boxShadow") != title.evaluate("a => getComputedStyle(a).boxShadow")
    assert end.evaluate("a => getComputedStyle(a).boxShadow") == cur["ring"]


SHAPE_JS = """as => as.map(a => { const c = getComputedStyle(a);
  return { ring: c.boxShadow, border: c.borderTopStyle, bg: c.backgroundColor, cur: a.getAttribute('aria-current') }; })"""


@pytest.mark.parametrize("how", ["solved", "skipped"])
def test_current_ring_shows_on_a_solved_or_skipped_current_link(browser, base_url, how):
    """The fixture's HUD is Level 1's. With Level 1 solved (or skipped), its
    link keeps the same second ring an unsolved current link has, on top of
    its own state look; a link in the same state that is not the current
    page has no ring."""
    rings = {}
    for mine in ("open", how):
        ctx = browser.new_context()
        try:
            page = ctx.new_page()
            if mine == "solved":
                inject(page, [1, 2])
            elif mine == "skipped":
                inject(page, [], skipped=(1, 2))
            page.goto(base_url + FIXTURE)
            shape = menu(page).locator("a.um-pip").evaluate_all(SHAPE_JS)
            rings[mine] = shape
        finally:
            ctx.close()
    plain, mine = rings["open"], rings[how]
    assert plain[0]["cur"] == "page" and mine[0]["cur"] == "page"
    assert plain[0]["ring"] != "none"
    assert mine[0]["ring"] == plain[0]["ring"]               # the same ring
    assert mine[1]["cur"] is None and mine[1]["ring"] == "none"    # same state, not current: no ring
    assert mine[0]["border"] == mine[1]["border"] and mine[0]["bg"] == mine[1]["bg"]
    if how == "solved":
        assert mine[0]["bg"] == "rgb(233, 162, 59)" and mine[0]["border"] == "solid"
    else:
        assert mine[0]["border"] == "dashed" and mine[0]["bg"] != "rgb(233, 162, 59)"


@pytest.mark.parametrize("how", ["open", "solved", "skipped"])
def test_current_mark_survives_forced_colors(browser, base_url, how):
    """Forced colors (Windows contrast themes) drop box shadows, so the
    current page's link gets a thicker border there; a skipped level's
    dashes stay."""
    ctx = browser.new_context(forced_colors="active")
    try:
        page = ctx.new_page()
        if how == "solved":
            inject(page, [1, 2])
        elif how == "skipped":
            inject(page, [], skipped=(1, 2))
        page.goto(base_url + FIXTURE)
        assert page.evaluate("matchMedia('(forced-colors: active)').matches")
        edges = menu(page).locator("a").evaluate_all("""as => as.map(a => { const c = getComputedStyle(a);
          const r = a.getBoundingClientRect();
          return { cur: a.getAttribute('aria-current'), w: parseFloat(c.borderTopWidth), style: c.borderTopStyle,
                   width: r.width, height: r.height }; })""")
        current_edges = [e for e in edges if e["cur"] == "page"]
        others = [e for e in edges if e["cur"] != "page"]
        assert len(current_edges) == 1 and len(others) == 6
        assert current_edges[0]["w"] >= 4, edges
        assert all(e["w"] == 2 for e in others), edges
        assert current_edges[0]["style"] == ("dashed" if how == "skipped" else "solid")
        assert all(e["width"] >= 24 and e["height"] >= 24 for e in edges), edges
    finally:
        ctx.close()
    # The title page's bar and the ending's HUD mark their own link the same way
    for query, idx in (("?page=title", 0), ("?page=ending", 6)):
        ctx = browser.new_context(forced_colors="active")
        try:
            page = ctx.new_page()
            page.goto(base_url + FIXTURE + query)
            widths = page.locator("nav.um-levelmenu a").evaluate_all(
                "as => as.map(a => parseFloat(getComputedStyle(a).borderTopWidth))")
            assert widths[idx] >= 4 and all(w == 2 for i, w in enumerate(widths) if i != idx), (query, widths)
        finally:
            ctx.close()


def test_menu_focus_ring(page, base_url):
    page.goto(base_url + FIXTURE)
    for _ in range(3):                 # Presenter view, Reset, then the menu's first link
        page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.closest('nav.um-levelmenu') !== null")
    out = page.evaluate("""(() => { const c = getComputedStyle(document.activeElement);
      return [c.outlineStyle, parseFloat(c.outlineWidth)]; })()""")
    assert out[0] == "solid" and out[1] >= 2, out


RING_JS = """() => { const a = document.activeElement, c = getComputedStyle(a), r = a.getBoundingClientRect();
  const reach = parseFloat(c.outlineOffset) + parseFloat(c.outlineWidth);
  const others = Array.from(a.closest('nav').querySelectorAll('a')).filter(x => x !== a).map(x => x.getBoundingClientRect());
  const clear = others.every(o => o.left >= r.right + reach + 1 || o.right <= r.left - reach - 1
    || o.top >= r.bottom + reach + 1 || o.bottom <= r.top - reach - 1);
  return { text: a.textContent.trim(), current: a.getAttribute('aria-current'), offset: parseFloat(c.outlineOffset),
           width: parseFloat(c.outlineWidth), clear }; }"""


@pytest.mark.parametrize("presenter", [False, True])
@pytest.mark.parametrize("width", [1280, 400])
def test_menu_focus_ring_stays_clear_of_the_next_link(page, base_url, width, presenter):
    """The focus ring sits close to its link (2 px away; 3 px on the current
    page's link, which has its own ring), so it never reaches a neighbor."""
    page.set_viewport_size({"width": width, "height": 800})
    if presenter:
        page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    seen = []
    for _ in range(7):
        page.keyboard.press("Tab")
        ring = page.evaluate(RING_JS)
        seen.append(ring["text"])
        assert ring["width"] == 3, ring
        assert ring["offset"] == (3 if ring["current"] == "page" else 2), ring
        assert ring["clear"], ring
    assert seen == TEXTS


def test_menu_tab_order(page, base_url):
    """Tab follows the bar as drawn: the buttons on its first row, then the
    seven menu links on its second row, in order."""
    page.goto(base_url + FIXTURE)
    seen, tops = [], []
    for _ in range(9):
        page.keyboard.press("Tab")
        seen.append(page.evaluate("document.activeElement.textContent.trim()"))
        tops.append(page.evaluate("document.activeElement.getBoundingClientRect().top"))
    assert seen == ["Presenter view", "Reset"] + TEXTS
    assert max(tops[:2]) < min(tops[2:])           # the menu row is below the buttons


def test_enter_on_menu_link_works_in_presenter_view(page, base_url):
    """N and P are Presenter keys; Enter on a focused menu link still follows it."""
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    link = menu(page).get_by_role("link", name="Level 3, not solved yet")
    link.focus()
    before = page.evaluate("window.scrollY")
    page.keyboard.press("n")                     # a section jump, not a page change
    assert page.url.endswith("engine.html")
    # ...and it really was a jump: focus left the link, or the page scrolled
    moved = page.evaluate("""([a, y]) => document.activeElement !== a || window.scrollY !== y""",
                          [link.element_handle(), before])
    assert moved
    assert page.evaluate("document.activeElement.closest('nav.um-levelmenu') === null")
    link.focus()
    with page.expect_navigation():
        page.keyboard.press("Enter")
    assert page.url.endswith("/levels/level-3.html")


def test_prev_next_row(page, base_url):
    page.goto(base_url + FIXTURE)
    nav = page.locator("#prevnext nav")
    assert nav.count() == 1
    assert nav.get_attribute("aria-label") == "Previous and next level"
    links = nav.locator("a")
    assert links.count() == 2
    prev, nxt = links.nth(0), links.nth(1)
    assert prev.get_attribute("href") == "../index.html"
    assert nxt.get_attribute("href") == "level-2.html"
    # What shows: an arrow and the page's name ("Previous: " / "Next: " are for screen readers)
    shown = """a => Array.from(a.children).filter(n => !n.classList.contains('visually-hidden'))
      .map(n => n.textContent)"""
    assert prev.evaluate(shown) == ["◀", "Title page"]
    assert nxt.evaluate(shown) == ["Level 2: Who Didn't Match?", "▶"]
    # Named for where they go; the arrows are decoration
    assert nav.get_by_role("link", name="Previous: Title page", exact=True).count() == 1
    assert nav.get_by_role("link", name="Next: Level 2: Who Didn't Match?", exact=True).count() == 1
    assert nav.locator("[aria-hidden='true']").count() == 2
    # The quiet ghost button, not the gold one
    for a in (prev, nxt):
        cls = a.get_attribute("class")
        assert "um-btn" in cls.split() and "um-btn-ghost" in cls.split()
        assert a.evaluate("a => getComputedStyle(a).backgroundColor") != "rgb(233, 162, 59)"
        box = a.bounding_box()
        assert box["height"] >= 44 and box["width"] >= 44
    # Always shown, solved or not
    assert nav.is_visible() and page.locator("#scene").is_hidden()


def test_prev_next_row_is_not_the_section_buttons_or_the_gold_next(page, base_url):
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    assert page.get_by_role("navigation", name="Previous and next level").count() == 1
    assert page.get_by_role("navigation", name="Sections", exact=True).count() == 1
    assert page.locator(".um-section-nav a").count() == 0
    # The gold Next button is unchanged
    nxt = page.locator("#next a.um-next-link")
    assert nxt.inner_text().strip() == "Next: Level 3, Inspect the Keys ▶"
    assert nxt.get_attribute("href") == "level-3.html"
    assert nxt.evaluate("a => getComputedStyle(a).backgroundColor") == "rgb(233, 162, 59)"
    assert "um-btn-ghost" not in nxt.get_attribute("class")


def test_prev_next_row_drops_unsafe_links(page, base_url):
    page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
      document.querySelector('#prevnext .um-pn-prev').setAttribute('href', 'javascript:window.__bad = 1');
    }, { capture: true, once: true });""")
    page.goto(base_url + FIXTURE)
    nav = page.locator("#prevnext nav")
    assert nav.locator("a").count() == 1
    assert nav.locator("a").get_attribute("href") == "level-2.html"


# ------------------------------------------------- progress stays current ----
def stored(page):
    return json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))


def test_second_tab_solve_reaches_the_first_tab(context, base_url):
    """Two tabs on the same site share saved progress. A solve in tab B shows
    in tab A's menu without a reload, and a later save from tab A (here, an
    answered dialogue question) keeps B's solve."""
    a = context.new_page()
    a.set_default_timeout(4000)
    a.goto(base_url + FIXTURE)
    assert names(a)[1] == "Level 1, not solved yet"
    b = context.new_page()
    b.set_default_timeout(4000)
    b.goto(base_url + FIXTURE)
    solve(b)
    assert names(b)[1] == "Level 1, solved"
    # Tab A hears about it (a storage event) and redraws
    a.wait_for_function(
        "document.querySelector('.um-hud nav.um-levelmenu a.um-pip').getAttribute('aria-label') === 'Level 1, solved'")
    assert a.locator(".um-hud .visually-hidden").first.text_content() == "Evidence: 1 of 5 found"
    assert "Badges 1" in a.locator(".um-hud").inner_text()
    assert a.locator("#board .um-card.is-open").count() == 1
    assert a.evaluate("UM_GAME.getProgress()") == [1]
    # A later write from tab A: answer its dialogue question
    a.click("#dq button:has-text('Next')")
    a.click("#dq button:has-text('Next')")
    a.locator("#dq .um-ask-opt").nth(1).click()
    saved = stored(a)
    assert saved["asked"] == {"l1-check-first": True}
    assert saved["levels"]["1"]["solved"] is True          # B's solve is still there
    assert saved["levels"]["1"]["answer"] == "42"
    # ...and tab B hears about A's write in turn, losing nothing
    b.wait_for_function(f"JSON.parse(localStorage.getItem('{STORE_KEY}')).asked['l1-check-first'] === true")
    b.evaluate("UM_GAME.awardBonus('Plot Twist', 'A test badge')")
    b.locator("dialog.um-badge-dialog button").click()
    saved = stored(b)
    assert saved["asked"] == {"l1-check-first": True} and saved["levels"]["1"]["solved"] is True
    assert "plot_twist" in saved["bonus"]


def test_skip_in_a_stale_tab_keeps_the_solve(context, base_url):
    """Tab A offers Skip after three wrong tries. The level is then solved in
    tab B: tab A's report box syncs to solved immediately (dropping Skip and
    revealing the scene). Even if Skip is clicked before a storage event
    arrives, it keeps the solve instead of overwriting it."""
    a = context.new_page()
    a.set_default_timeout(4000)
    a.goto(base_url + FIXTURE)
    for value in ("5", "6", "8"):
        a.fill("#um-report-1", value)
        a.locator("#um-report-1").press("Enter")
    a.locator(".um-skip").wait_for()
    b = context.new_page()
    b.set_default_timeout(4000)
    b.goto(base_url + FIXTURE)
    solve(b)
    a.wait_for_function(
        "document.querySelector('.um-hud nav.um-levelmenu a.um-pip').getAttribute('aria-label') === 'Level 1, solved'")
    assert a.locator(".um-skip").count() == 0
    assert a.locator("#um-report-1").is_disabled()
    assert a.locator("#scene").is_visible()
    assert a.locator("#d3 .um-answer").inner_text() == "42"
    saved = stored(a)
    assert saved["levels"]["1"]["solved"] is True
    assert "skipped" not in saved["levels"]["1"]

    # Pre-storage-event race: Skip is clicked after localStorage changed
    # without a storage event reaching this tab yet.
    a.evaluate(f"localStorage.removeItem('{STORE_KEY}')")
    c = context.new_page()
    c.set_default_timeout(4000)
    c.goto(base_url + FIXTURE)
    for value in ("5", "6", "8"):
        c.fill("#um-report-1", value)
        c.locator("#um-report-1").press("Enter")
    c.locator(".um-skip").wait_for()
    c.evaluate(f"localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(state([1])))})")
    c.locator(".um-skip").click()
    saved = stored(c)
    assert saved["levels"]["1"]["solved"] is True
    assert "skipped" not in saved["levels"]["1"]
    assert c.locator(".um-skip").count() == 0
    assert c.locator("#um-report-1").is_disabled()
    assert c.locator("#scene").is_visible()
    assert names(c)[1] == "Level 1, solved"


def test_reset_in_another_tab_reaches_this_one(context, base_url):
    a = context.new_page()
    a.set_default_timeout(4000)
    inject_once = f"""try {{ if (!localStorage.getItem('seeded')) {{ localStorage.setItem('seeded', '1');
      localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(state([1, 2], skipped=(3,))))}); }} }} catch (e) {{}}"""
    a.add_init_script(inject_once)
    a.goto(base_url + FIXTURE)
    assert names(a)[1:4] == ["Level 1, solved", "Level 2, solved", "Level 3, skipped"]
    assert a.locator("#um-report-1").is_disabled()
    assert a.locator("#scene").is_visible()
    b = context.new_page()
    b.set_default_timeout(4000)
    b.goto(base_url + FIXTURE)
    b.evaluate(f"localStorage.removeItem('{STORE_KEY}')")       # what clearing site data does
    a.wait_for_function(
        "document.querySelectorAll('.um-hud nav.um-levelmenu a.is-on, .um-hud nav.um-levelmenu a.is-skipped').length === 0")
    assert names(a) == ["Title page"] + OPEN + ["Ending"]
    assert a.locator("#um-report-1").is_enabled()
    assert a.locator("#scene").is_hidden()
    assert a.locator("#fill-anywhere .um-answer").inner_text() == "?"


def test_other_storage_keys_do_not_redraw(page, base_url):
    """Only the progress key matters: another key changing is ignored."""
    page.goto(base_url + FIXTURE)
    page.evaluate("window.__l3 = document.querySelectorAll('.um-hud nav.um-levelmenu a')[3]")
    page.evaluate(f"""() => {{
      localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(state([4])))});
      window.dispatchEvent(new StorageEvent('storage', {{ key: 'something-else', storageArea: localStorage }})); }}""")
    assert names(page)[4] == "Level 4, not solved yet"
    page.evaluate(f"window.dispatchEvent(new StorageEvent('storage', {{ key: '{STORE_KEY}', storageArea: localStorage }}))")
    assert names(page)[4] == "Level 4, solved"
    assert page.evaluate("window.__l3 === document.querySelectorAll('.um-hud nav.um-levelmenu a')[3]")


def test_page_restored_from_back_forward_cache_reloads_progress(page, base_url):
    """A page brought back by the Back button can be the old page, kept in
    memory, with old progress. The browser says so with a `pageshow` event
    whose `persisted` is true. (Sent by hand here: the cache itself cannot
    be driven reliably in a headless test browser.)"""
    page.goto(base_url + FIXTURE)
    assert names(page)[1] == "Level 1, not solved yet"
    # Progress changes while this page is "away" (no storage event reaches a cached page)
    page.evaluate(f"localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(state([1, 2])))})")
    assert names(page)[1] == "Level 1, not solved yet"
    # An ordinary first show changes nothing
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: false }))")
    assert names(page)[1] == "Level 1, not solved yet"
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
    assert names(page)[1:3] == ["Level 1, solved", "Level 2, solved"]
    assert page.locator(".um-hud .visually-hidden").first.text_content() == "Evidence: 2 of 5 found"
    assert page.locator("#fill-anywhere .um-answer").inner_text() == "TEST"
    # A later write from this page keeps what it just loaded
    page.evaluate("UM_GAME.awardBonus('Plot Twist', 'A test badge')")
    saved = stored(page)
    assert saved["levels"]["2"]["solved"] is True and "plot_twist" in saved["bonus"]


# ------------------------------------------------------- offset fallback ----
FIXTURE_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "engine.html"


def serve_fixture_at(page, base_url, path, meta=None):
    """The fixture page, served at another path (its own assets sit at
    ../../game/, which from /levels/ still resolves to /game/)."""
    html = FIXTURE_FILE.read_text(encoding="utf-8")
    if meta is not None:
        html = html.replace("<meta charset=\"utf-8\">", f'<meta charset="utf-8">\n<meta name="quarto:offset" content="{meta}">')
    page.route("**" + path, lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
    page.goto(base_url + path)
    return menu(page)


def test_menu_links_without_the_offset_meta_on_a_level_page(page, base_url):
    """Quarto's quarto:offset meta gives the way back to the site root. If it
    is ever missing, a page under /levels/ falls back to "../" instead of
    building levels/levels/..."""
    nav = serve_fixture_at(page, base_url, "/levels/level-1.html")
    assert page.locator('meta[name="quarto:offset"]').count() == 0
    links = nav.locator("a")
    assert links.evaluate_all("as => as.map(a => a.getAttribute('href'))") == ["../" + h for h in HREFS]
    assert links.evaluate_all("as => as.map(a => a.href)") == [base_url + "/" + h for h in HREFS]
    assert not any("levels/levels" in h for h in links.evaluate_all("as => as.map(a => a.href)"))


def test_menu_links_without_the_offset_meta_elsewhere(page, base_url):
    """No meta and not under /levels/: the page is taken to be at the root,
    as before (a folder merely named like one is not a level page)."""
    nav = serve_fixture_at(page, base_url, "/ending.html")
    assert nav.locator("a").evaluate_all("as => as.map(a => a.getAttribute('href'))") == HREFS
    nav = serve_fixture_at(page, base_url, "/levels/deeper/page.html")
    assert nav.locator("a").evaluate_all("as => as.map(a => a.getAttribute('href'))") == HREFS


def test_offset_meta_wins_when_present(page, base_url):
    nav = serve_fixture_at(page, base_url, "/levels/level-1.html", meta="../")
    assert nav.locator("a").evaluate_all("as => as.map(a => a.getAttribute('href'))") == ["../" + h for h in HREFS]
    nav = serve_fixture_at(page, base_url, "/levels/level-2.html", meta="./")
    assert nav.locator("a").evaluate_all("as => as.map(a => a.getAttribute('href'))") == ["./" + h for h in HREFS]


# ------------------------------------------------------------ case board ----
def test_board_cards_never_say_locked(page, base_url):
    """Levels are never locked, so an unsolved card says "Not solved yet"."""
    inject(page, [2], skipped=(3,))
    page.goto(base_url + FIXTURE)
    bodies = page.locator("#board .um-card-body").all_inner_texts()
    assert bodies == ["Not solved yet", "Test evidence 2", "Skipped", "Not solved yet", "Not solved yet"]
    assert "locked" not in page.locator("body").inner_text().lower()
    # The longer label still fits its card on one line, at phone width too
    for width in (1280, 400):
        page.set_viewport_size({"width": width, "height": 800})
        for body in page.locator("#board .um-card:not(.is-open):not(.is-skipped) .um-card-body").all():
            lines = body.evaluate("n => { const r = document.createRange(); r.selectNodeContents(n); return r.getClientRects().length; }")
            assert lines == 1, (width, lines)
            card = body.evaluate("n => { const c = n.closest('.um-card'); return c.scrollWidth <= c.clientWidth; }")
            assert card, width
