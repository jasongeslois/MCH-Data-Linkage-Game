"""Title page, tested against the rendered site in _site/."""

FOOTER = "All data, places, organizations and people in this game are fictional and synthetic."


def test_index(page, site_url):
    page.goto(site_url + "/index.html")
    h1 = page.locator("h1.um-title-h")
    assert h1.inner_text().strip() == "THE UNMATCHED: An Atlantis Data Linkage Case"
    assert "An R learning game about Title V maternal health data" in page.locator(".um-title").inner_text()
    assert FOOTER in page.locator("footer").inner_text()

    start = page.get_by_role("link", name="Start Level 1")
    # Quarto's site script rewrites links at runtime, so check where it resolves
    assert start.evaluate("a => a.href") == site_url + "/levels/level-1.html"
    start.click()
    page.wait_for_url("**/levels/level-1.html")


def test_index_report_help_fits_every_answer(page, site_url):
    """The help text fits a number and Level 2's list of IDs."""
    page.goto(site_url + "/index.html")
    text = page.locator("main").inner_text()
    assert "type what your code found (a number, or a list of IDs)" in text
    assert "type the number your code found" not in text


def test_index_privacy_and_disclaimer(page, site_url):
    page.goto(site_url + "/index.html")
    text = page.locator("main").inner_text()
    assert "R runs in your browser. Your code and answers never leave your device." in text
    # Honest about the one network dependency
    assert "webR" in text and "first" in text
    assert "synthetic" in text.lower()


def test_index_game_scripts_load(page, site_url):
    page.goto(site_url + "/index.html")
    page.locator(".um-title.is-ready").wait_for()
    assert page.locator(".um-title-art svg[role=img]").count() == 1


def test_index_title_art_size(page, site_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(site_url + "/index.html")
    art = page.locator(".um-title-art svg")
    art.wait_for()
    w, h = art.evaluate("n => [n.getBoundingClientRect().width, n.getBoundingClientRect().height]")
    assert abs(w / h - 8 / 3) < 0.02 and 600 < w <= 768


def test_index_start_link_is_relative():
    """The site must work under any repo path, so the shipped link is relative."""
    from pathlib import Path
    import re
    html = (Path(__file__).resolve().parents[2] / "_site" / "index.html").read_text(encoding="utf-8")
    hrefs = re.findall(r'href="([^"]*level-1\.html)"', html)
    assert hrefs and all(h in ("levels/level-1.html", "./levels/level-1.html") for h in hrefs), hrefs


LEVELS = [(1, "Level 1: Recreate the Number", "Live"),
          (2, "Level 2: Who Didn\u2019t Match?", "Live"),
          (3, "Level 3: Inspect the Keys", "Live"),
          (4, "Level 4: Repair the Link", "Take-home"),
          (5, "Level 5: Report to the Director", "Take-home")]


def test_index_level_links(page, site_url):
    from progress_state import inject
    page.goto(site_url + "/index.html")
    items = page.locator(".um-levels li")
    assert items.count() == 5
    for i, (n, title, kind) in enumerate(LEVELS):
        item = items.nth(i)
        link = item.get_by_role("link", name=title)
        assert link.evaluate("a => a.href") == f"{site_url}/levels/level-{n}.html"
        assert kind in item.inner_text()
        assert "✓" not in item.inner_text()
    ending = page.get_by_role("link", name="Closing the case")
    assert ending.evaluate("a => a.href") == site_url + "/ending.html"

    # After Level 1 is solved, its entry shows a check and says so in words
    inject(page, [1])
    page.reload()
    page.locator(".um-levels.is-ready").wait_for()
    first = items.nth(0)
    assert "✓" in first.inner_text()
    assert first.locator(".visually-hidden").inner_text().strip() == "(solved)"
    for i in range(1, 5):
        assert "✓" not in items.nth(i).inner_text()
        assert items.nth(i).locator(".visually-hidden").count() == 0


def test_index_marks_skipped(page, site_url):
    """A skipped level reads "(skipped)" on the title page and gets no check."""
    from progress_state import inject
    inject(page, [1], skipped=(2,))
    page.goto(site_url + "/index.html")
    page.locator(".um-levels.is-ready").wait_for()
    items = page.locator(".um-levels li")
    second = items.nth(1)
    assert "(skipped)" in second.get_by_role("link").inner_text()
    assert "✓" not in second.inner_text()
    assert second.locator(".visually-hidden").count() == 0
    assert "✓" in items.nth(0).inner_text()
    for i in range(2, 5):
        assert "(skipped)" not in items.nth(i).inner_text()


def test_index_how_to_play_covers_help_skip_and_questions(page, site_url):
    page.goto(site_url + "/index.html")
    text = " ".join(page.locator("main").inner_text().split()).replace("\u2019", "'")
    how = text[text.index("How to play"):text.index("Levels 1 to 3")]
    assert "where to look" in how.lower(), how
    assert "Skip and continue" in how, how
    assert "skipped levels earn no badge and keep the case open" in how.lower(), how
    assert "they don't affect your score" in how, how
