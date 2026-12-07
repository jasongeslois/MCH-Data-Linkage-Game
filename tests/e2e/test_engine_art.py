"""Art display sizes and labels: portraits, badges, banner, photo and title."""
import pytest

FIXTURE = "/tests/fixtures/engine.html"


def css_box(locator):
    """Laid-out CSS width and height, ignoring transforms (the pop animation, the tilted photo)."""
    return locator.evaluate("n => { const s = getComputedStyle(n); return [parseFloat(s.width), parseFloat(s.height)]; }")


def open_badge(page):
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    dlg = page.locator("dialog.um-badge-dialog")
    dlg.wait_for()
    return dlg


def presenter(page):
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")


@pytest.mark.parametrize("width,px", [(1280, 192), (400, 144)])
def test_portrait_css_size(page, base_url, width, px):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(base_url + FIXTURE)
    art = page.locator("#d1 .um-portrait .um-sprite")
    assert css_box(art) == [px, px]
    assert art.get_attribute("viewBox") == "0 0 96 96"


def test_portrait_grows_in_presenter_view(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    presenter(page)
    page.goto(base_url + FIXTURE)
    w, h = css_box(page.locator("#d1 .um-portrait .um-sprite"))
    assert w == h and w >= 240


def test_dialogue_text_keeps_room_beside_portrait(page, base_url):
    """The text column stays readable next to the larger portrait."""
    for width in (1280, 700):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(base_url + FIXTURE)
        body = page.locator("#d1 .um-dialogue-body")
        assert css_box(body)[0] >= 280, width


def test_robert_portrait_is_labeled(page, base_url):
    page.goto(base_url + FIXTURE)
    page.fill("#um-report-1", "42")
    page.click("button:has-text('Report')")
    page.locator("dialog.um-badge-dialog button").click()
    art = page.locator("#d3 .um-portrait [data-sprite]")
    assert art.get_attribute("data-sprite") == "robert_neutral"
    assert art.get_attribute("role") == "img"
    assert "Robert Nguyen" in art.get_attribute("aria-label")


def test_banner_renders_and_is_decorative(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + FIXTURE)
    banner = page.locator("#banner")
    assert banner.get_attribute("aria-hidden") == "true"
    art = banner.locator("svg.um-sprite")
    assert art.get_attribute("data-sprite") == "banner_l1"
    assert art.get_attribute("aria-hidden") == "true"
    assert art.get_attribute("role") is None
    w, h = css_box(art)
    assert abs(w / h - 4) < 0.05
    # Full content width
    assert abs(w - css_box(page.locator("main"))[0]) < 24


def test_banner_for_a_level_without_art_shows_nothing(page, base_url):
    page.goto(base_url + FIXTURE)
    page.locator("#banner .um-sprite").wait_for()
    none = page.locator("#banner-none")
    assert none.locator("svg").count() == 0
    assert not none.is_visible()


def test_badge_art_size(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + FIXTURE)
    dlg = open_badge(page)
    assert css_box(dlg.locator(".um-badge-art .um-sprite")) == [96, 96]


def test_presenter_grows_badge_dialog_and_hud(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + FIXTURE)
    hud_font = page.locator(".um-hud").evaluate("n => parseFloat(getComputedStyle(n).fontSize)")
    dlg = open_badge(page)
    small_art = css_box(dlg.locator(".um-badge-art .um-sprite"))[0]
    small_dlg = css_box(dlg)[0]
    small_name = dlg.locator(".um-badge-name").evaluate("n => parseFloat(getComputedStyle(n).fontSize)")

    # Same page again, unsolved, in Presenter view
    page.evaluate("localStorage.clear()")
    presenter(page)
    page.goto(base_url + FIXTURE)
    big_hud_font = page.locator(".um-hud").evaluate("n => parseFloat(getComputedStyle(n).fontSize)")
    dlg = open_badge(page)
    assert css_box(dlg.locator(".um-badge-art .um-sprite"))[0] >= 1.4 * small_art
    assert css_box(dlg)[0] > small_dlg
    assert dlg.locator(".um-badge-name").evaluate("n => parseFloat(getComputedStyle(n).fontSize)") > small_name
    assert big_hud_font > hud_font


def test_sarah_photo_size(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + FIXTURE)
    art = page.locator("#board .um-photo .um-sprite")
    assert css_box(art) == [128, 128]
    assert art.get_attribute("viewBox") == "0 0 64 64"


@pytest.mark.parametrize("width", [1280, 400])
def test_title_art_size(page, base_url, width):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(base_url + FIXTURE)
    art = page.locator("#title .um-title-art .um-sprite")
    w, h = css_box(art)
    assert abs(w / h - 8 / 3) < 0.02
    assert w <= 768
    if width == 1280:
        assert w == 768
    assert "chain" in art.get_attribute("aria-label")
