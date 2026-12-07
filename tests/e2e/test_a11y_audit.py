"""Accessibility audit of every rendered page, in light and dark mode.

axe-core (a test-only copy in tests/vendor/axe-core/, never shipped) runs on
each page twice: before any level is solved, and with every level solved, so
the on-solve scenes, the map marks and the full case board are checked too.
The other tests cover what axe can't: keyboard focus, live feedback, alt
text and reduced motion.

The level pages download webR and its packages, so these need network access.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from progress_state import STORE_KEY, inject, state

ROOT = Path(__file__).resolve().parents[2]
AXE = (ROOT / "tests" / "vendor" / "axe-core" / "axe.min.js").read_text()
WEBR_READY_MS = 120_000
RUN_MS = 60_000
PAGES = ["/index.html"] + [f"/levels/level-{i}.html" for i in range(1, 6)] + ["/ending.html"]
LEVELS = [p for p in PAGES if "/levels/" in p]
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]


# The linkage strips start apart and slide together once in view; axe can
# misread colors while they move. Bring each shown one into view and let it
# settle (motion stays on, as players see it).
SETTLE_LINKAGE_JS = """i => document.querySelectorAll('.um-linkage')[i]
  .scrollIntoView({ block: 'center', behavior: 'instant' })"""
LINKAGE_STILL_JS = """i => { const n = document.querySelectorAll('.um-linkage')[i];
  if (!n.getClientRects().length) return true;   // hidden: axe skips it too
  return !n.classList.contains('is-armed') && !n.classList.contains('is-animating'); }"""


def open_page(page, url):
    page.goto(url)
    if "/levels/" in url:
        # Code editors are drawn once webR is ready
        page.locator(".exercise-editor-btn-run-code:not(.disabled)").first.wait_for(timeout=WEBR_READY_MS)
    page.wait_for_timeout(500)   # let the engine finish drawing
    for i in range(page.locator(".um-linkage").count()):
        page.evaluate(SETTLE_LINKAGE_JS, i)
        page.wait_for_function(LINKAGE_STILL_JS, arg=i, timeout=10_000)
    page.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")


def axe_problems(page):
    """Serious and critical axe violations on the page, as readable lines."""
    page.add_script_tag(content=AXE)
    res = page.evaluate("t => axe.run(document, { runOnly: { type: 'tag', values: t } })", AXE_TAGS)
    return [f"{v['impact']} {v['id']}: {[n['target'] for n in v['nodes']][:3]}"
            for v in res["violations"] if v["impact"] in ("serious", "critical")]


def solve_all(page):
    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [STORE_KEY, json.dumps(state(range(1, 6)))])


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("path", PAGES)
def test_axe_no_serious_violations(page, site_url, path, scheme):
    page.emulate_media(color_scheme=scheme)
    open_page(page, site_url + path)
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    # Every page has the level menu, so it is audited in both states
    assert page.locator("nav.um-levelmenu a").count() == 7
    before = axe_problems(page)
    solve_all(page)
    open_page(page, site_url + path)
    assert page.locator("nav.um-levelmenu a.is-on").count() == 5
    after = axe_problems(page)
    assert before == [] and after == [], {"unsolved": before, "solved": after}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("path", ["/index.html", "/levels/level-3.html", "/ending.html"])
def test_axe_level_menu_mixed_states(page, site_url, path, scheme):
    """The level menu with a solved, a skipped and three open levels (on Level 3
    the skipped level is also the current page), and the previous / next
    level row, pass axe in both themes."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [1], skipped=(3,))
    open_page(page, site_url + path)
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    nav = page.locator("nav.um-levelmenu")
    assert nav.locator("a.is-on").count() == 1 and nav.locator("a.is-skipped").count() == 1
    assert nav.locator("a[aria-current='page']").count() == 1
    if path != "/index.html":
        expect(page.get_by_role("navigation", name="Previous and next level")).to_be_visible()
    assert axe_problems(page) == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_axe_level1_asked_and_skipped(page, site_url, scheme):
    """Level 1 with its dialogue question answered and its report skipped:
    the reply, the where-to-look line and the skipped scene pass axe too."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [], skipped=(1,), asked=("l1-check-first",))
    open_page(page, site_url + "/levels/level-1.html")
    assert page.locator(".um-ask-reply").count() == 1
    expect(page.locator('.um-on-solve[data-level="1"]')).to_be_visible()
    expect(page.locator(".um-report .um-where")).to_be_visible()
    assert axe_problems(page) == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_axe_ending_open_with_skipped(page, site_url, scheme):
    """The ending with one level skipped: the case stays open, the status line
    links back to the skipped level, and the page passes axe."""
    page.emulate_media(color_scheme=scheme)
    inject(page, [1, 2, 3, 4], skipped=(5,))
    open_page(page, site_url + "/ending.html")
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    expect(page.locator(".um-ending-status ul.um-ending-skipped a")).to_be_visible()
    closed = page.locator(".um-ending-closed")
    assert closed.count() == 1          # the wrapper is there, and hidden
    expect(closed).to_be_hidden()
    assert axe_problems(page) == []


@pytest.mark.parametrize("path", LEVELS)
def test_code_editors_have_names(page, site_url, path):
    """Each code editor is named after its cell's caption, for screen readers."""
    open_page(page, site_url + path)
    editors = page.locator(".exercise-editor .cm-content")
    assert editors.count() > 0
    for i in range(editors.count()):
        ed = editors.nth(i)
        caption = ed.evaluate("n => n.closest('.exercise-editor').querySelector('.card-header').innerText.split('\\n')[0].trim()")
        assert ed.get_attribute("aria-label") == f"Code: {caption}", caption
        assert ed.get_attribute("tabindex") == "0"


def test_dark_run_button_text_contrast(page, site_url):
    """The Run Code button on the light teal of dark mode uses dark text."""
    page.emulate_media(color_scheme="dark")
    open_page(page, site_url + "/levels/level-1.html")
    color = page.locator(".exercise-editor-btn-run-code").first.evaluate("n => getComputedStyle(n).color")
    assert color == "rgb(20, 28, 43)", color   # body-bg #141C2B


# Order is judged by document position, not by an element's index: code
# editors add and drop lines as they scroll, which shifts every later index.
FOCUS_JS = """
() => {
  const a = document.activeElement;
  if (!a || a === document.body) return null;
  const prev = window.__umPrevFocus, first = window.__umFirstFocus;
  const back = !!(prev && prev !== a && (a.compareDocumentPosition(prev) & Node.DOCUMENT_POSITION_FOLLOWING));
  const same = prev === a, wrapped = !!(first && first === a && prev);
  if (!first) window.__umFirstFocus = a;
  window.__umPrevFocus = a;
  const cs = getComputedStyle(a);
  const r = a.getBoundingClientRect();
  return { back, same, wrapped, tag: a.tagName, cls: String(a.className).slice(0, 60), text: (a.innerText || a.value || '').slice(0, 30),
           pos: Array.from(document.querySelectorAll('*')).indexOf(a),
           visible: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden',
           outline: [cs.outlineStyle, cs.outlineWidth, cs.outlineColor], shadow: cs.boxShadow,
           editor: !!a.closest('.cm-editor') };
}
"""


def _alpha(color):
    """Opacity of a computed CSS color (rgb() or rgba()), 0 to 1."""
    m = re.match(r"rgba?\(([^)]*)\)", color.strip())
    if not m:
        return 1.0 if color.strip() not in ("", "transparent") else 0.0
    parts = [p for p in re.split(r"[\s,/]+", m.group(1)) if p]
    return float(parts[3]) if len(parts) > 3 else 1.0


def has_focus_ring(hit):
    """A real, visible focus indicator: a solid-enough outline at least 2px
    wide in a non-transparent color, or a box-shadow that has blur or spread
    and a non-transparent color. A shadow of 0px 0px 0px 0px, or one in a
    transparent color, doesn't count."""
    style, width, color = hit["outline"]
    if style not in ("none", "hidden") and _px(width) >= 2 and _alpha(color) > 0:
        return True
    shadow = hit["shadow"]
    if not shadow or shadow == "none":
        return False
    # Split the shadow list on commas outside rgb(...)
    for one in re.split(r",(?![^()]*\))", shadow):
        color_m = re.search(r"rgba?\([^)]*\)", one)
        color = color_m.group(0) if color_m else "rgb(0, 0, 0)"
        rest = one.replace(color, "").replace("inset", "")
        lengths = [float(x) for x in re.findall(r"-?[\d.]+(?=px)", rest)]
        blur = lengths[2] if len(lengths) > 2 else 0.0
        spread = lengths[3] if len(lengths) > 3 else 0.0
        if (blur > 0 or spread > 0) and _alpha(color) > 0:
            return True
    return False


def _px(text):
    """The number in a CSS length such as "2px"."""
    m = re.match(r"\s*(-?[\d.]+)", text or "")
    return float(m.group(1)) if m else 0.0


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("path", PAGES)
def test_keyboard_pass(page, site_url, path, scheme):
    """Tab through the whole page: every stop is visible, shows a focus ring, and
    the order follows the page (no trap, no jumps back)."""
    page.emulate_media(color_scheme=scheme)
    open_page(page, site_url + path)
    seen = []
    for _ in range(250):
        page.keyboard.press("Tab")
        hit = page.evaluate(FOCUS_JS)
        if hit is None or hit["wrapped"]:
            break      # wrapped to the browser or the first stop: the whole page was reached
        if hit["back"]:
            pytest.fail(f"Focus jumped back: {seen[-1]} then {hit}")
        if not hit["same"]:
            seen.append(hit)
    else:
        pytest.fail(f"Tab never wrapped after 250 presses (a trap?): {seen[-3:]}")
    assert len(seen) > 3, seen
    for h in seen:
        assert h["visible"], h
        assert has_focus_ring(h), h
    if "/levels/" in path:
        assert any(h["editor"] for h in seen)
        assert any(h["tag"] == "INPUT" for h in seen)        # the report box
    # Exercise buttons were tabbed past, not pressed
    assert page.locator(".exercise-solution:not(.d-none)").count() == 0


@pytest.mark.parametrize("path", PAGES)
def test_sprites_have_text_or_are_hidden(page, site_url, path):
    """Every drawn sprite either has a name (role=img and a label) or is hidden
    from screen readers, and banners are always hidden."""
    solve_all_first = path != "/index.html"
    page.goto(site_url + path)
    if solve_all_first:
        solve_all(page)
        page.reload()
    page.wait_for_timeout(500)
    sprites = page.locator(".um-sprite")
    assert sprites.count() > 0
    bad = sprites.evaluate_all("""ns => ns.filter(n => {
        if (n.closest('[aria-hidden=true]')) return false;
        return !(n.getAttribute('role') === 'img' && (n.getAttribute('aria-label') || '').trim());
      }).map(n => n.outerHTML.slice(0, 120))""")
    assert bad == [], bad
    banners = page.locator(".um-banner")
    for i in range(banners.count()):
        assert banners.nth(i).get_attribute("aria-hidden") == "true"


def test_exercise_feedback_is_announced(page, site_url):
    """quarto-live's grading message sits in a live region, so it is read out."""
    page.goto(site_url + "/levels/level-3.html")
    page.locator("#step2 .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)
    code = page.locator("#step2 .cm-content").inner_text().replace("___", "mother_dob")
    page.locator("#step2 .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    grade = page.locator("#step2 .exercise-grade")
    grade.wait_for(timeout=RUN_MS)
    # A live region that existed before the message repeats it
    live = page.locator("#step2 .um-grade-live[role=status]")
    assert live.count() == 1
    page.wait_for_function("() => /Correct/.test(document.querySelector('#step2 .um-grade-live').textContent)")
    assert "visually-hidden" in live.get_attribute("class")
    # A later run that ends in an error replaces the message, so no stale
    # "Correct!" is left behind
    page.locator("#step2 .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text("n_mmdd <- (")
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.wait_for_function("() => /not be valid R code/.test(document.querySelector('#step2 .um-grade-live').textContent)",
                           timeout=RUN_MS)
    assert "Correct" not in live.text_content()
    # Run correctly again, then Start Over: the grade goes away, and so does
    # the hidden copy of it
    page.locator("#step2 .cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    page.wait_for_function("() => /Correct/.test(document.querySelector('#step2 .um-grade-live').textContent)",
                           timeout=RUN_MS)
    page.locator("#step2 .btn-exercise-editor", has_text="Start Over").click()
    page.locator("#step2 .exercise-grade").wait_for(state="detached", timeout=RUN_MS)
    page.wait_for_function("() => document.querySelector('#step2 .um-grade-live').textContent === ''",
                           timeout=5_000)
    # The Director's report box announces its feedback too
    assert page.locator(".um-report .um-feedback").get_attribute("role") == "status"


@pytest.mark.parametrize("path", PAGES)
def test_reduced_motion(page, site_url, path):
    """With reduced motion on, the engine knows it and nothing on the page moves."""
    page.emulate_media(reduced_motion="reduce")
    page.goto(site_url + path)
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.classList.contains('um-reduce-motion')")
    moving = page.evaluate("""() => Array.from(document.querySelectorAll('body *')).filter(n => {
        const cs = getComputedStyle(n);
        const anim = cs.animationName !== 'none' && parseFloat(cs.animationDuration) > 0.01;
        const trans = cs.transitionDuration.split(',').some(d => parseFloat(d) > 0.01);
        return anim || trans;
      }).map(n => n.tagName + '.' + String(n.className).slice(0, 50))""")
    assert moving == [], moving


# The three teaching pictures, shown: the births bar sketch needs its level
# solved (Levels 1 and 5); the fan-out is checked in both toggle states.
PICTURES = [(1, ".um-flow"), (3, ".um-keycompare"), (4, ".um-fanout"), (5, ".um-flow")]


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("level,picture", PICTURES)
def test_axe_teaching_pictures_shown(page, site_url, level, picture, scheme):
    page.emulate_media(color_scheme=scheme)
    inject(page, [level])
    open_page(page, site_url + f"/levels/level-{level}.html")
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    shown = page.locator(picture + ".is-ready")
    assert shown.count() == 1
    expect(shown).to_be_visible()
    problems = axe_problems(page)
    if picture == ".um-fanout":
        page.locator(".um-fanout-toggle").click()
        assert page.locator(".um-fanout-toggle").get_attribute("aria-pressed") == "true"
        problems += page.evaluate(
            "t => axe.run(document, { runOnly: { type: 'tag', values: t } })"
            ".then(r => r.violations.filter(v => ['serious', 'critical'].includes(v.impact))"
            ".map(v => v.impact + ' ' + v.id + ': ' + JSON.stringify(v.nodes.map(n => n.target).slice(0, 3))))",
            AXE_TAGS)
    assert problems == [], problems
