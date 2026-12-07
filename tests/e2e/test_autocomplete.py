"""The code editor's autocomplete popup is readable in both page themes.

Site test: the completions come from webR, so it downloads webR and its
packages (network access, up to a couple of minutes). A popup that never
opens fails the test: a skipped contrast check would prove nothing.
"""
import re
from pathlib import Path

import pytest

from test_layout_polish import contrast, rgb

LEVEL = "/levels/level-1.html"
WEBR_READY_MS = 120_000
POPUP_MS = 10_000
TRIES = 3

# Text color of a node and the first non-transparent background behind it
COLORS_JS = """n => {
  const bgOf = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor;
    if (!/rgba\\(.*, 0\\)$/.test(c) && c !== 'transparent') return c; } return 'rgb(255, 255, 255)'; };
  const c = getComputedStyle(n);
  return { color: c.color, bg: bgOf(n), weight: parseInt(c.fontWeight, 10),
           line: c.textDecorationLine, text: n.textContent };
}"""


def open_popup(page):
    """Type the start of a function name in Step 2's editor and ask for
    completions; True once the popup shows options."""
    page.locator("#step2 .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)
    page.locator("#step2 .cm-content").click()
    page.keyboard.press("Control+End")
    page.keyboard.press("Enter")
    page.keyboard.type("gro")
    for _ in range(TRIES):
        page.keyboard.press("Control+Space")
        try:
            page.locator(".cm-tooltip-autocomplete li").first.wait_for(timeout=POPUP_MS)
            return True
        except Exception:
            continue
    return False


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_autocomplete_contrast(browser, site_url, scheme):
    ctx = browser.new_context(color_scheme=scheme)
    try:
        page = ctx.new_page()
        page.set_default_timeout(4000)
        page.goto(site_url + LEVEL)
        assert open_popup(page), (
            f"No autocomplete popup opened after {TRIES} tries of Ctrl+Space "
            f"({POPUP_MS // 1000} s each) in the Level 1 Step 2 editor")
        assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
        pop = page.locator(".cm-tooltip.cm-tooltip-autocomplete")
        selected = pop.locator("ul > li[aria-selected]").first
        unselected = pop.locator("ul > li:not([aria-selected])").first
        assert selected.count() == 1 and unselected.count() == 1
        checks = {
            "popup": pop,
            "option": unselected.locator(".cm-completionLabel"),
            "selected option": selected.locator(".cm-completionLabel"),
            "matched text": unselected.locator(".cm-completionMatchedText"),
            "matched text (selected)": selected.locator(".cm-completionMatchedText"),
        }
        for name, loc in checks.items():
            s = loc.evaluate(COLORS_JS)
            ratio = contrast(rgb(s["color"]), rgb(s["bg"]))
            assert ratio >= 4.5, (scheme, name, round(ratio, 2), s)
        # Detail text and the info panel, when the completion source gives any
        for sel in (".cm-completionDetail", ".cm-completionInfo"):
            for loc in page.locator(sel).all():
                s = loc.evaluate(COLORS_JS)
                if s["text"].strip():
                    assert contrast(rgb(s["color"]), rgb(s["bg"])) >= 4.5, (scheme, sel, s)
        # The matched letters are marked by more than color
        for loc in (checks["matched text"], checks["matched text (selected)"]):
            s = loc.evaluate(COLORS_JS)
            assert "underline" in s["line"] and s["weight"] >= 600, s
        # The selected option stands apart from the others by its background
        sel_bg = selected.evaluate(COLORS_JS)["bg"]
        other_bg = unselected.evaluate(COLORS_JS)["bg"]
        assert sel_bg != other_bg
    finally:
        ctx.close()


def test_selected_row_rule_outranks_editor_theme():
    """CodeMirror injects its own theme rules at run time; the light selected-row
    rule starts at body so it can never tie with them on specificity."""
    css = (Path(__file__).resolve().parents[2] / "game" / "game.css").read_text(encoding="utf-8")
    sels = [m.group(1).strip() for m in re.finditer(r"([^{}]*li\[aria-selected\][^{}]*)\{", css)]
    light = [s for s in sels if "quarto-dark" not in s]
    assert light, sels
    for sel in light:
        for part in sel.split(","):
            part = re.sub(r"/\*.*?\*/", "", part, flags=re.S).strip()
            assert part.startswith("body "), part
