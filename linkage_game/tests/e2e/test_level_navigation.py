"""Moving between levels on the rendered site: the level menu on every page,
the previous / next level row, and no answer shown by moving ahead."""
import re

import pytest
from playwright.sync_api import expect

from progress_state import inject

PAGES = ["/index.html"] + [f"/levels/level-{i}.html" for i in range(1, 6)] + ["/ending.html"]
LEVELS = PAGES[1:6]
TEXTS = ["Title", "1", "2", "3", "4", "5", "Ending"]
TITLES = {1: "Recreate the Number", 2: "Who Didn’t Match?", 3: "Inspect the Keys",
          4: "Repair the Link", 5: "Report to the Director"}
# Each page's own heading, to tell that a link landed on the right page
H1 = {"/index.html": "THE UNMATCHED: An Atlantis Data Linkage Case", "/ending.html": "Closing the case",
      **{f"/levels/level-{i}.html": f"Level {i}: {t}" for i, t in TITLES.items()}}
# Previous and next page for each page that has the row (None: no such link)
ROW = {"/levels/level-1.html": (("Title page", "/index.html"), ("Level 2: Who Didn’t Match?", "/levels/level-2.html")),
       "/levels/level-2.html": (("Level 1: Recreate the Number", "/levels/level-1.html"),
                                ("Level 3: Inspect the Keys", "/levels/level-3.html")),
       "/levels/level-3.html": (("Level 2: Who Didn’t Match?", "/levels/level-2.html"),
                                ("Level 4: Repair the Link", "/levels/level-4.html")),
       "/levels/level-4.html": (("Level 3: Inspect the Keys", "/levels/level-3.html"),
                                ("Level 5: Report to the Director", "/levels/level-5.html")),
       "/levels/level-5.html": (("Level 4: Repair the Link", "/levels/level-4.html"),
                                ("Ending: Closing the case", "/ending.html")),
       "/ending.html": (("Level 5: Report to the Director", "/levels/level-5.html"), None)}


def menu(page):
    nav = page.locator("nav.um-levelmenu")
    nav.wait_for()
    return nav


def h1(page):
    return " ".join(page.locator("main h1").first.inner_text().split())


def same_page(url, want):
    """Quarto's own script shortens links to index.html to the folder ("/")
    when the site is served over http; both name the title page."""
    trim = lambda u: re.sub(r"/index\.html$", "/", u)
    return trim(url) == trim(want)


def presenter(page):
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")


@pytest.mark.parametrize("path", PAGES)
def test_menu_on_every_page(page, site_url, path):
    """One menu per page; every link is relative, resolves to the right page
    and loads (HTTP 200); the current page is marked."""
    # Record the href attribute set by game.js before quarto-nav.js can
    # rewrite links[i].href to an absolute http:// URL on DOMContentLoaded.
    page.add_init_script("""(() => {
      const sa = Element.prototype.setAttribute;
      Element.prototype.setAttribute = function (k, v) {
        if (k === 'href' && this.tagName === 'A') this.dataset.umRawHref = v;
        return sa.call(this, k, v);
      };
    })();""")
    page.goto(site_url + path)
    nav = menu(page)
    assert nav.count() == 1
    assert page.get_by_role("navigation", name="Levels", exact=True).count() == 1
    links = nav.locator("a")
    assert links.evaluate_all("as => as.map(a => a.textContent.trim())") == TEXTS
    raw = links.evaluate_all("as => as.map(a => a.dataset.umRawHref ?? a.getAttribute('href'))")
    for href in raw:      # relative: works under any path and from file:
        assert not re.match(r"^([a-z]+:|/)", href), href
    hrefs = links.evaluate_all("as => as.map(a => a.href)")
    assert len(hrefs) == len(PAGES) and all(same_page(u, site_url + p) for u, p in zip(hrefs, PAGES)), hrefs
    for p in PAGES:
        assert page.request.get(site_url + p).status == 200, p
    cur = nav.locator("a[aria-current]")
    assert cur.count() == 1 and cur.get_attribute("aria-current") == "page"
    assert cur.inner_text().strip() == TEXTS[PAGES.index(path)]
    # In the HUD on the levels and the ending; in a bar of its own on the title page
    host = ".um-menubar" if path == "/index.html" else ".um-hud"
    assert nav.evaluate("(n, sel) => n.closest(sel) !== null", host)


@pytest.mark.parametrize("path", PAGES)
def test_menu_links_land_on_the_right_page(page, site_url, path):
    """From each page, follow every menu link: nothing is gated, with nothing solved."""
    for i, target in enumerate(PAGES):
        page.goto(site_url + path)
        with page.expect_navigation():
            menu(page).locator("a").nth(i).click()
        assert same_page(page.url, site_url + target), (page.url, site_url + target)
        assert h1(page) == H1[target]
        assert menu(page).locator("a[aria-current='page']").inner_text().strip() == TEXTS[i]


def test_menu_states_follow_progress_across_pages(page, site_url):
    inject(page, [1, 2], skipped=(3,))
    for path in PAGES:
        page.goto(site_url + path)
        names = menu(page).locator("a").evaluate_all("as => as.map(a => a.getAttribute('aria-label'))")
        assert names == ["Title page", "Level 1, solved", "Level 2, solved", "Level 3, skipped",
                         "Level 4, not solved yet", "Level 5, not solved yet", "Ending"], path


@pytest.mark.parametrize("path", list(ROW))
def test_prev_next_row_targets(page, site_url, path):
    page.goto(site_url + path)
    nav = page.get_by_role("navigation", name="Previous and next level")
    nav.wait_for()
    assert nav.count() == 1
    expect(nav).to_be_visible()             # with nothing solved
    prev, nxt = ROW[path]
    assert nav.locator("a").count() == (2 if nxt else 1)
    for word, cls, want in (("Previous", "um-pn-prev", prev), ("Next", "um-pn-next", nxt)):
        if not want:
            assert nav.locator(f"a.{cls}").count() == 0
            continue
        label, target = want
        link = nav.get_by_role("link", name=f"{word}: {label}", exact=True)
        assert link.count() == 1
        assert link.evaluate("(a, c) => a.classList.contains(c) && a.classList.contains('um-btn-ghost')", cls)
        assert same_page(link.evaluate("a => a.href"), site_url + target)
        assert page.request.get(site_url + target).status == 200
    # The last thing in the page's main content
    assert page.evaluate("""() => { const row = document.querySelector('.um-prevnext');
      const rest = Array.from(document.querySelectorAll('main h2, main .um-board, main .um-report, main .um-next'));
      return rest.every(n => row.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_PRECEDING); }""")
    # Follow each link
    for cls, want in (("um-pn-prev", prev), ("um-pn-next", nxt)):
        if not want:
            continue
        page.goto(site_url + path)
        with page.expect_navigation():
            page.locator(f".um-prevnext a.{cls}").click()
        assert same_page(page.url, site_url + want[1])
        assert h1(page) == H1[want[1]]


@pytest.mark.parametrize("path", list(ROW))
def test_prev_next_row_links_are_relative_in_the_page_source(page, site_url, path):
    """As shipped (before any script runs), so the site works under any path
    and from file:."""
    html = page.request.get(site_url + path).text()
    block = re.search(r'<div class="um-prevnext">(.*?)</div>', html, re.S).group(1)
    hrefs = re.findall(r'href="([^"]+)"', block)
    assert len(hrefs) == (2 if ROW[path][1] else 1)
    for href in hrefs:
        assert not re.match(r"^([a-z]+:|/)", href), href
        assert href.endswith(".html")


def test_title_page_has_no_prev_next_row(page, site_url):
    page.goto(site_url + "/index.html")
    menu(page)
    assert page.locator(".um-prevnext").count() == 0


@pytest.mark.parametrize("path", LEVELS)
def test_gold_next_button_unchanged(page, site_url, path):
    """The gold Next button still appears only after a solve or a skip, and
    still goes where it did."""
    n = int(re.search(r"level-(\d)", path).group(1))
    page.goto(site_url + path)
    menu(page)
    nxt = page.locator(".um-next a.um-next-link")
    assert nxt.count() == 1
    expect(nxt).to_be_hidden()
    # (The button's label is an attribute, which Pandoc leaves with a straight apostrophe)
    want = (f"Next: Level {n + 1}, {TITLES[n + 1]}".replace("’", "'") if n < 5 else "Next: Closing the case")
    assert " ".join(nxt.text_content().split()) == want + " ▶"
    assert nxt.evaluate("a => a.href") == site_url + PAGES[n + 1]
    assert "um-btn-ghost" not in nxt.get_attribute("class")


@pytest.mark.parametrize("path", LEVELS)
def test_unsolved_level_opened_from_the_menu_shows_no_answer(page, site_url, path):
    """Jump to a level from the title page's menu with nothing solved: the
    on-solve scenes stay hidden, every answer span is "?", and nothing is
    marked solved."""
    n = int(re.search(r"level-(\d)", path).group(1))
    page.goto(site_url + "/index.html")
    with page.expect_navigation():
        menu(page).get_by_role("link", name=f"Level {n}, not solved yet", exact=True).click()
    assert page.url == site_url + path
    menu(page)
    page.locator(".um-report input").first.wait_for()
    assert page.evaluate("UM_GAME.getProgress()") == [] and page.evaluate("UM_GAME.getSkipped()") == []
    scenes = page.locator(".um-on-solve")
    assert scenes.count() >= 1
    for i in range(scenes.count()):
        expect(scenes.nth(i)).to_be_hidden()
    answers = page.locator(".um-answer").evaluate_all("ns => ns.map(n => n.textContent.trim())")
    assert answers and set(answers) == {"?"}, answers
    assert page.locator(".um-report.is-solved, .um-report.is-skipped").count() == 0
    assert page.locator(".um-map-mark, .um-map-status").count() == 0
    assert page.locator(".um-board .um-note.is-struck").count() == 0
    assert page.locator(".um-board .um-card.is-open").count() == 0
    assert menu(page).locator("a.is-on, a.is-skipped").count() == 0
    assert "Badges 0" in page.locator(".um-hud").inner_text()


def test_early_ending_from_the_menu_keeps_the_case_open(page, site_url):
    """Level 1 solved, Level 2 skipped, then the ending from the menu: the
    status line and the hidden closing scene are as they were before the
    menu existed."""
    inject(page, [1], skipped=(2,))
    page.goto(site_url + "/levels/level-1.html")
    with page.expect_navigation():
        menu(page).get_by_role("link", name="Ending", exact=True).click()
    assert page.url == site_url + "/ending.html"
    status = page.locator(".um-ending-status")
    expect(status).to_be_visible()
    assert status.inner_text().startswith("Solve all five levels to close the case. You've solved 1.")
    skipped = status.locator("ul.um-ending-skipped a")
    assert skipped.count() == 1
    assert skipped.inner_text() == "Level 2: Who Didn't Match? (skipped)"
    closed = page.locator(".um-ending-closed")
    assert closed.count() == 1
    expect(closed).to_be_hidden()
    for d in page.locator(".um-dialogue").all():
        assert d.is_hidden()
    visible = " ".join(page.locator("body").inner_text().split()).lower()
    for claim in ("case closes", "case is closed", "case closed", "what you learned",
                  "one theory is left standing", "corrected 2025 smm"):
        assert claim not in visible, claim
    assert page.locator(".um-answer").evaluate_all(
        "ns => ns.filter(n => n.getClientRects().length).map(n => n.textContent.trim())") == []


def test_early_ending_nothing_solved(page, site_url):
    page.goto(site_url + "/index.html")
    with page.expect_navigation():
        menu(page).get_by_role("link", name="Ending", exact=True).click()
    status = page.locator(".um-ending-status")
    expect(status).to_be_visible()
    assert status.inner_text().strip() == "Solve all five levels to close the case. You've solved 0."
    expect(page.locator(".um-ending-closed")).to_be_hidden()
    assert page.locator(".um-board .um-note.is-struck").count() == 0


@pytest.mark.parametrize("pres", [False, True])
@pytest.mark.parametrize("path", PAGES)
def test_no_sideways_scroll_at_400(page, site_url, path, pres):
    page.set_viewport_size({"width": 400, "height": 800})
    if pres:
        presenter(page)
    inject(page, [1, 2, 3, 4, 5], bonus=True)      # the widest HUD: "Level 5/5", "Badges 6"
    page.goto(site_url + path)
    nav = menu(page)
    page.wait_for_timeout(300)
    # The whole page, on every page, in Presenter view too: no sideways scroll
    over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert over <= 0, over
    for sel in (".um-hud", ".um-menubar", ".um-prevnext"):
        box = page.locator(sel)
        if box.count():
            assert box.evaluate("n => n.scrollWidth <= n.clientWidth"), sel
    # Every menu link and row link is inside the window
    edges = page.locator("nav.um-levelmenu a, .um-prevnext a").evaluate_all(
        "as => as.map(a => { const r = a.getBoundingClientRect(); return [r.left, r.right, r.width, r.height]; })")
    for left, right, w, h in edges:
        assert left >= 0 and right <= 400, edges
    sizes = nav.locator("a").evaluate_all(
        "as => as.map(a => { const r = a.getBoundingClientRect(); return [r.width, r.height]; })")
    assert all(w >= 24 and h >= 24 for w, h in sizes), sizes


ROWS_JS = """sel => Array.from(document.querySelectorAll(sel))
  .map(n => { const r = n.getBoundingClientRect(); return [r.top, r.bottom, r.left, r.right]; })"""


@pytest.mark.parametrize("path", PAGES)
def test_menu_fits_presenter_at_1280x720(page, site_url, path):
    """Presenter view at 1280x720 with every level and the bonus solved: the
    bar is two tidy rows (title, level, badges and buttons; then the menu),
    inside its box and on the first screen."""
    page.set_viewport_size({"width": 1280, "height": 720})
    presenter(page)
    inject(page, [1, 2, 3, 4, 5], bonus=True)
    page.goto(site_url + path)
    nav = menu(page)
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")
    host = page.locator(".um-menubar" if path == "/index.html" else ".um-hud")
    assert host.evaluate("n => n.scrollWidth <= n.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    hb = host.bounding_box()
    links = page.evaluate(ROWS_JS, "nav.um-levelmenu a")
    assert len(links) == 7
    assert max(t for t, *_ in links) < min(b for _, b, *_ in links), links     # the menu is one row
    for t, b, l, r in links:
        assert l >= hb["x"] and r <= hb["x"] + hb["width"], (links, hb)
        assert t >= hb["y"] and b <= hb["y"] + hb["height"], (links, hb)
        assert b - t >= 24 and r - l >= 24
    if path != "/index.html":
        items = page.evaluate(ROWS_JS, ".um-hud > .um-hud-title, .um-hud > .um-hud-item:not(.um-hud-warn),"
                                       " .um-hud-actions .um-btn")
        assert len(items) == 5
        assert max(t for t, *_ in items) < min(b for _, b, *_ in items), items   # the first row is one row
        assert max(b for _, b, *_ in items) <= min(t for t, *_ in links)          # the menu row is under it
        assert hb["y"] + hb["height"] <= 720                                    # on the first screen
        assert hb["height"] <= 130, hb                                           # two rows, no more
    assert nav.is_visible()


@pytest.mark.parametrize("path", ["/levels/level-1.html", "/ending.html"])
def test_prev_next_row_clear_of_section_buttons(page, site_url, path):
    """Presenter view: at the bottom of the page, the fixed Prev / Next section
    buttons don't cover the previous / next level links."""
    page.set_viewport_size({"width": 1280, "height": 720})
    presenter(page)
    page.goto(site_url + path)
    menu(page)
    page.evaluate("window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' })")
    page.wait_for_timeout(300)
    fixed = page.locator(".um-section-nav").bounding_box()
    for a in page.locator(".um-prevnext a").all():
        b = a.bounding_box()
        apart = (b["x"] + b["width"] <= fixed["x"] or fixed["x"] + fixed["width"] <= b["x"]
                 or b["y"] + b["height"] <= fixed["y"] or fixed["y"] + fixed["height"] <= b["y"])
        assert apart, (b, fixed)
        # And the link is the thing under its own center (nothing sits on top)
        assert a.evaluate("""a => { const r = a.getBoundingClientRect();
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return !!hit && a.contains(hit); }""")
