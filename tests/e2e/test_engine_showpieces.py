import pytest
from test_layout_polish import contrast, rgb

FIXTURE = "/tests/fixtures/engine.html"


def solve_level_1(page):
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()


def test_viewer_text_is_real(page, base_url):
    page.goto(base_url + FIXTURE)
    viewer = page.locator("#viewer")
    assert "na.rm = TRUE" in viewer.inner_text()
    circled = viewer.locator("code .um-circle")
    assert circled.count() == 1
    assert circled.inner_text() == "na.rm = TRUE"
    assert viewer.locator(".um-circle").count() == 2
    assert "(mismatch)" in viewer.locator(".um-mismatch").text_content()
    assert viewer.locator(".um-viewer-title").inner_text() == "RECORD VIEWER · CASE FILE 01"


def test_linkage_status_not_color_only(page, base_url):
    page.goto(base_url + FIXTURE)
    pairs = page.locator("#linkage .um-pair")
    assert pairs.count() == 2
    texts = [pairs.nth(i).inner_text() for i in range(2)]
    assert "✓" in texts[0] and "✗" not in texts[0]
    assert "✗" in texts[1]
    table = page.locator("#linkage table")
    assert table.count() == 1
    assert table.locator("tbody tr").count() == 2
    assert table.evaluate("t => !t.closest('[aria-hidden=true]')")
    assert page.locator("#linkage .um-strips").get_attribute("aria-hidden") == "true"


KEPT = "Kept · hospital columns NA"
KEPT_SR = "The birth is kept, with no hospital stay."


def test_unmatched_pair_keeps_birth(page, base_url):
    """A no-match pair keeps its birth (a left join keeps every birth): only
    the stay side and the link show the no-match."""
    page.goto(base_url + FIXTURE)
    page.wait_for_selector("#linkage.is-ready")
    matched = page.locator("#linkage .um-pair.is-matched")
    broken = page.locator("#linkage .um-pair.is-broken")
    assert matched.count() == 1 and broken.count() == 1
    birth = broken.locator(".um-strip-birth")
    stay = broken.locator(".um-strip-stay")
    kept = birth.locator(".um-strip-kept")
    assert kept.count() == 1
    assert kept.inner_text() == KEPT
    after = "n => getComputedStyle(n, '::after').backgroundImage + '|' + getComputedStyle(n, '::after').backgroundColor"
    assert birth.evaluate(after) == matched.locator(".um-strip-birth").evaluate(after)
    assert "gradient" not in birth.evaluate(after)
    # The stay keeps the hazard stripes and is marked unlinked
    assert "is-unlinked" in stay.get_attribute("class")
    assert "repeating-linear-gradient" in stay.evaluate(after)
    assert stay.locator(".um-strip-kept").count() == 0
    assert "✗ NO MATCH" in broken.locator(".um-link-chip").inner_text()
    assert broken.locator(".um-link.is-broken .um-chain").count() == 1
    # Screen readers: the hidden table says the birth stays, as its own sentence
    rows = page.locator("#linkage table tbody tr")
    assert KEPT_SR in rows.nth(1).text_content()
    assert KEPT_SR not in rows.nth(0).text_content()
    assert rows.nth(1).locator("td").nth(2).text_content() == "✗ No match. " + KEPT_SR
    # Matched pairs are unchanged
    assert matched.locator(".um-strip-kept, .is-unlinked").count() == 0


STRIP_CONTRAST_JS = """n => {
  const bgOf = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor;
    if (!/rgba\\(.*, 0\\)$/.test(c) && c !== 'transparent') return c; } return 'rgb(255, 255, 255)'; };
  let op = 1; for (let e = n; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity);
  return { color: getComputedStyle(n).color, bg: bgOf(n), opacity: op };
}"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_unmatched_pair_contrast(browser, base_url, scheme):
    ctx = browser.new_context(color_scheme=scheme, reduced_motion="reduce")
    try:
        page = ctx.new_page()
        page.goto(base_url + FIXTURE)
        page.wait_for_selector("#linkage.is-ready")
        broken = page.locator("#linkage .um-pair.is-broken")
        targets = [broken.locator(".um-strip-kept"),
                   broken.locator(".um-strip-stay .um-strip-body"),
                   broken.locator(".um-strip-stay .um-strip-tag")]
        for t in targets:
            s = t.evaluate(STRIP_CONTRAST_JS)
            assert s["opacity"] == 1, s          # faded by color, so the measured contrast is real
            assert contrast(rgb(s["color"]), rgb(s["bg"])) >= 4.5, s
    finally:
        ctx.close()


def test_unmatched_pair_reduced_motion(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + FIXTURE)
    page.locator("#linkage").scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    for s in page.locator("#linkage .um-pair.is-broken .um-strip").all():
        assert s.evaluate("n => getComputedStyle(n).animationName") == "none"
    kept = page.locator("#linkage .um-strip-kept")
    assert kept.is_visible()
    assert kept.evaluate("n => getComputedStyle(n).animationName") == "none"


def test_linkage_replay_keyboard(page, base_url):
    page.goto(base_url + FIXTURE)
    for _ in range(40):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement && document.activeElement.textContent.includes('Replay')"):
            break
    else:
        raise AssertionError("Replay button not reachable by Tab")
    page.evaluate("document.querySelector('#linkage').classList.remove('is-animating')")
    page.keyboard.press("Enter")
    page.wait_for_selector("#linkage.is-animating")


def test_reduced_motion(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + FIXTURE)
    page.locator("#linkage").scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    strips = page.locator("#linkage .um-strip")
    assert strips.count() == 4
    for i in range(4):
        s = strips.nth(i)
        assert s.evaluate("n => getComputedStyle(n).animationName") == "none"
        assert s.evaluate("n => getComputedStyle(n).transform") == "none"
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    art = page.locator("dialog.um-badge-dialog .um-badge-art")
    art.wait_for()
    assert "um-pop" in art.get_attribute("class")
    assert art.evaluate("n => getComputedStyle(n).animationName") == "none"


def test_badge_art_pops(page, base_url):
    page.goto(base_url + FIXTURE)
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    art = page.locator("dialog.um-badge-dialog .um-badge-art")
    art.wait_for()
    assert art.evaluate("n => getComputedStyle(n).animationName") == "um-pop"
    img = art.locator("[data-sprite]")
    assert img.get_attribute("data-sprite") == "badge_join_inspector"
    assert img.get_attribute("aria-hidden") == "true"
    assert img.get_attribute("aria-label") is None
    secs = art.evaluate("n => parseFloat(getComputedStyle(n).animationDuration)")
    assert 0 < secs <= 0.4


def test_board_strikes_on_solve(page, base_url):
    page.goto(base_url + FIXTURE)
    note = page.locator("#board .um-note", has_text="SMM really fell by half")
    assert note.count() == 1
    assert not note.inner_text().startswith("✗ Ruled out:")
    assert "is-struck" not in note.get_attribute("class")
    assert page.locator("#board .um-note").count() == 5
    photo = page.locator("#board .um-photo [role=img]")
    assert photo.count() == 1
    assert photo.get_attribute("aria-label").startswith("Pinned photo: Sarah Lee, former analyst, smiling")
    solve_level_1(page)
    note = page.locator("#board .um-note", has_text="SMM really fell by half")
    assert note.inner_text().startswith("✗ Ruled out:")
    assert "Match rate fell to 42% in 2025" in note.inner_text()
    assert note.locator("s, del").count() == 1
    # Other theories stay open; the linkage theory is never struck
    assert page.locator("#board .um-note.is-struck").count() == 1
    assert "Recreate the Number" in page.locator("#board").inner_text()


def test_presenter_toggle(page, base_url):
    page.goto(base_url + FIXTURE)
    btn = page.locator(".um-hud button", has_text="Presenter view")
    assert btn.get_attribute("aria-pressed") == "false"
    btn.click()
    assert btn.get_attribute("aria-pressed") == "true"
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")
    base = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    dlg = page.evaluate("parseFloat(getComputedStyle(document.querySelector('#d1')).fontSize)")
    assert abs(dlg / base - 1.35) < 0.02
    page.reload()
    btn = page.locator(".um-hud button", has_text="Presenter view")
    assert btn.get_attribute("aria-pressed") == "true"
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")
    btn.click()
    assert btn.get_attribute("aria-pressed") == "false"
    assert not page.evaluate("document.documentElement.classList.contains('um-presenter')")


def test_title_block(page, base_url):
    page.goto(base_url + FIXTURE)
    t = page.locator("#title")
    assert t.locator("h1").inner_text() == "THE UNMATCHED: An Atlantis Data Linkage Case"
    assert t.locator("p").first.inner_text() == "An R learning game about Title V maternal health data"
    assert t.locator(".um-title-art [role=img]").count() == 1
    assert "broken" in t.locator(".um-title-art [role=img]").get_attribute("aria-label")


def test_exercise_buttons_ignore_tab(page, base_url):
    """quarto-live buttons click on any keydown; only Enter and Space should."""
    page.goto(base_url + FIXTURE)
    page.focus("#qlbtn")
    page.keyboard.press("Tab")
    page.focus("#qlbtn")
    page.keyboard.press("Shift+Tab")
    assert page.evaluate("window.qlClicks") == 0
    page.focus("#qlbtn")
    page.keyboard.press("Enter")
    assert page.evaluate("window.qlClicks") == 1
    page.focus("#qlbtn")
    page.keyboard.press(" ")
    assert page.evaluate("window.qlClicks") == 2


def test_pixel_font_is_jersey(page, base_url):
    page.goto(base_url + FIXTURE)
    fam = page.evaluate("getComputedStyle(document.querySelector('.um-hud-title')).fontFamily")
    assert fam.startswith('"Jersey 10"'), fam
    loaded = page.evaluate("document.fonts.load('16px \"Jersey 10\"').then(f => f.length)")
    assert loaded >= 1
    assert page.evaluate("document.fonts.check('16px \"Jersey 10\"')")


STRIPS_INSIDE_JS = """
() => {
  const box = document.querySelector('#linkage').getBoundingClientRect();
  return Array.from(document.querySelectorAll('#linkage .um-strip')).map(s => {
    const r = s.getBoundingClientRect();
    return { cls: s.className, left: r.left - box.left, right: box.right - r.right };
  });
}
"""


def _assert_strips_inside(page):
    for s in page.evaluate(STRIPS_INSIDE_JS):
        assert s["left"] >= 0 and s["right"] >= 0, s



@pytest.mark.parametrize("width", [1280, 400])
@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_linkage_strips_never_clipped(page, base_url, width, motion):
    page.emulate_media(reduced_motion=motion)
    page.set_viewport_size({"width": width, "height": 720})
    page.goto(base_url + FIXTURE)
    page.wait_for_selector("#linkage.is-ready")
    if motion == "no-preference":
        # Below the fold, the strips wait apart for the snap-together animation.
        assert page.evaluate("document.querySelector('#linkage').classList.contains('is-armed')")
    _assert_strips_inside(page)
    page.locator("#linkage").scroll_into_view_if_needed()
    page.wait_for_function("!document.querySelector('#linkage').classList.contains('is-armed')"
                           " && !document.querySelector('#linkage').classList.contains('is-animating')",
                           timeout=6000)
    _assert_strips_inside(page)
