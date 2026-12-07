"""Layout polish on the rendered Level 1 page: dialogue spacing, the
Presenter-view HUD row, the dark-mode banner edge and Sarah's pinned print."""
import re

import pytest

LEVEL = "/levels/level-1.html"
FIXTURE = "/tests/fixtures/engine.html"
LONG_LINE = ("This is a much longer line of dialogue that runs across several rows of "
             "text so the text column grows taller than the portrait beside it, which "
             "checks that the Next button still follows the text closely. ") * 2


def presenter(page):
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")


def rgb(s):
    return [float(x) for x in re.findall(r"[\d.]+", s)[:3]]


def luminance(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


GAP_JS = """box => {
  const ps = Array.from(box.querySelectorAll('.um-dialogue-text p')).filter(p => p.getClientRects().length);
  const last = ps[ps.length - 1].getBoundingClientRect();
  const nav = box.querySelector('.um-dialogue-nav').getBoundingClientRect();
  return nav.top - last.bottom;
}"""


@pytest.mark.parametrize("width", [1280, 400])
@pytest.mark.parametrize("pres", [False, True])
@pytest.mark.parametrize("length", ["short", "long"])
def test_next_button_follows_the_text(page, site_url, width, pres, length):
    """No empty band between Brian's first line and the Next row."""
    page.set_viewport_size({"width": width, "height": 900})
    if pres:
        presenter(page)
    page.goto(site_url + LEVEL)
    box = page.locator(".um-dialogue.is-ready").first
    box.wait_for()
    assert "Brian Walker" in box.inner_text()
    if length == "long":
        box.locator(".um-dialogue-text p").first.evaluate("(p, t) => { p.textContent = t; }", LONG_LINE)
    gap = box.evaluate(GAP_JS)
    assert 0 <= gap <= 24, gap
    # The portrait keeps its size
    px = 240 if (pres and width > 600) else (192 if width > 600 else 144)
    w = box.locator(".um-portrait .um-sprite").evaluate("n => n.getBoundingClientRect().width")
    assert w == px


def test_presenter_hud_is_two_rows_at_1280(page, site_url):
    """The bar's first row (title, level, badges, both buttons), then the
    level menu as a second row under it."""
    page.set_viewport_size({"width": 1280, "height": 800})
    presenter(page)
    page.goto(site_url + LEVEL)
    page.locator(".um-hud .um-presenter-btn").wait_for()
    tops = page.evaluate("""Array.from(document.querySelectorAll(
        '.um-hud > .um-hud-title, .um-hud > .um-hud-item:not(.um-hud-warn), .um-hud-actions .um-btn'))
      .map(n => { const r = n.getBoundingClientRect(); return [r.top, r.bottom]; })""")
    assert len(tops) == 5      # title, level, badges and the two buttons
    # Every item overlaps the vertical band of every other: one row
    lo = max(t for t, _ in tops)
    hi = min(b for _, b in tops)
    assert lo < hi, tops
    # The level menu (seven links) is one row of its own, directly under that row
    menu = page.evaluate("""Array.from(document.querySelectorAll('.um-hud nav.um-levelmenu a'))
      .map(n => { const r = n.getBoundingClientRect(); return [r.top, r.bottom]; })""")
    assert len(menu) == 7
    assert max(t for t, _ in menu) < min(b for _, b in menu), menu
    assert max(b for _, b in tops) <= min(t for t, _ in menu), (tops, menu)
    # Buttons stay usable touch targets and larger than in normal view
    btns = page.evaluate("""Array.from(document.querySelectorAll('.um-hud-actions .um-btn'))
      .map(n => [n.getBoundingClientRect().height, parseFloat(getComputedStyle(n).fontSize)])""")
    assert all(h >= 44 for h, _ in btns), btns


def test_hud_wraps_tidily_at_400(page, site_url):
    page.set_viewport_size({"width": 400, "height": 800})
    presenter(page)
    page.goto(site_url + LEVEL)
    hud = page.locator(".um-hud")
    hud.locator(".um-presenter-btn").wait_for()
    assert hud.evaluate("n => n.scrollWidth <= n.clientWidth")


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_banner_edge_contrast(page, site_url, scheme):
    """WCAG 1.4.11: the banner's outer edge is at least 3:1 against the page."""
    page.emulate_media(color_scheme=scheme)
    page.goto(site_url + LEVEL)
    art = page.locator(".um-banner.is-ready .um-sprite")
    art.wait_for()
    s = art.evaluate("""n => { const c = getComputedStyle(n);
      return { style: c.outlineStyle, width: parseFloat(c.outlineWidth), color: c.outlineColor,
               page: getComputedStyle(document.body).backgroundColor,
               dark: document.body.classList.contains('quarto-dark') }; }""")
    assert s["dark"] == (scheme == "dark")
    if scheme == "dark":
        assert s["style"] == "solid" and s["width"] >= 2, s
        assert contrast(rgb(s["color"]), rgb(s["page"])) >= 3, s


def test_linkage_400px(page, site_url):
    """Level 1's no-match pair at phone width: the kept label stays inside its
    strip and the page never scrolls sideways."""
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 400, "height": 800})
    page.goto(site_url + LEVEL)
    page.wait_for_selector(".um-linkage.is-ready")
    kept = page.locator(".um-linkage .um-pair.is-broken .um-strip-kept")
    assert kept.count() == 1
    kept.scroll_into_view_if_needed()
    assert kept.is_visible()
    s = kept.evaluate("""n => { const k = n.getBoundingClientRect();
      const st = n.closest('.um-strip'); const r = st.getBoundingClientRect();
      return { k: [k.left, k.right, k.top, k.bottom], s: [r.left, r.right, r.top, r.bottom],
               kw: n.scrollWidth, kc: n.clientWidth, sw: st.scrollWidth, sc: st.clientWidth }; }""")
    kl, kr, kt, kb = s["k"]
    sl, sr, st, sb = s["s"]
    assert sl <= kl and kr <= sr and st <= kt and kb <= sb, s
    assert s["kw"] <= s["kc"] and s["sw"] <= s["sc"], s
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


@pytest.mark.parametrize("pres", [False, True])
def test_kept_label_keeps_phrase_together(page, site_url, pres):
    """At desktop width the kept label never breaks inside "hospital columns NA"."""
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 1280, "height": 800})
    if pres:
        presenter(page)
    page.goto(site_url + LEVEL)
    page.wait_for_selector(".um-linkage.is-ready")
    kept = page.locator(".um-linkage .um-pair.is-broken .um-strip-kept")
    assert kept.inner_text() == "Kept · hospital columns NA"
    phrase = kept.locator(".um-strip-kept-what")
    assert phrase.inner_text() == "hospital columns NA"
    tops = phrase.evaluate("n => { const r = document.createRange(); r.selectNodeContents(n);"
                           " return Array.from(r.getClientRects()).map(x => Math.round(x.top)); }")
    assert len(set(tops)) == 1, tops
    assert kept.evaluate("n => n.scrollWidth <= n.clientWidth")


def test_sarah_print_has_one_frame(page, base_url):
    """The art draws its own white print border, so CSS adds no second frame."""
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + FIXTURE)
    fig = page.locator("#board .um-photo")
    fig.locator(".um-sprite").wait_for()
    s = fig.evaluate("""n => { const c = getComputedStyle(n);
      const cap = getComputedStyle(n.querySelector('figcaption'));
      const board = getComputedStyle(n.closest('.um-board'));
      return { pad: [c.paddingTop, c.paddingRight, c.paddingBottom, c.paddingLeft],
               bg: c.backgroundColor, border: c.borderTopWidth,
               cap: cap.color, board: board.backgroundColor }; }""")
    assert s["pad"] == ["0px"] * 4, s
    assert s["bg"] in ("rgba(0, 0, 0, 0)", "transparent"), s
    assert s["border"] == "0px", s
    assert contrast(rgb(s["cap"]), rgb(s["board"])) >= 4.5, s
    art = fig.locator(".um-sprite").evaluate("n => [parseFloat(getComputedStyle(n).width), parseFloat(getComputedStyle(n).height)]")
    assert art == [128, 128]
