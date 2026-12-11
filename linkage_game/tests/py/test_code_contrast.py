"""The code colors keep their contrast, checked without a browser.

Reads the two page themes (styles/code-light.theme, styles/code-dark.theme)
and the Record Viewer's copy of the dark colors in game/game.css, and works
out every role color against every background that code is shown on. It also
checks that the ratio table in the header of game.css says what the colors
really give, and that the roles that share a hue family differ in lightness,
so they stay apart for color-blind viewers and on a washed-out projector.
"""
import json
import math
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / "game" / "game.css").read_text(encoding="utf-8")
HEADER = CSS[:CSS.index("@font-face")]
AA = 4.5
SEPARATION = 1.3      # (lighter + 0.05) / (darker + 0.05) between two role colors

# Role -> the theme style that carries it (the other styles of a role share
# its color: tests/py/test_code_fences.py checks that)
ROLES = {"plain": "Normal", "comment": "Comment", "function": "Function", "operator": "Operator",
         "argument": "Attribute", "string": "String", "number": "DecVal", "error": "Error"}
# The role's row label in the header table
ROW = {"plain": "plain names", "comment": "comment", "function": "function", "operator": "operator",
       "argument": "argument", "string": "string", "number": "number", "error": "error message"}
# Every background code sits on, in the header table's column order. The
# band is the editor's translucent current-line color over the editor (see
# test_band_is_the_blend_it_claims); the two static-block colors are what the
# browser shows for Quarto's translucent block fill (measured in
# tests/e2e/test_code_colors.py, which checks the real pages).
GROUNDS = {
    "light": {"editor": "#FBF7EE", "band": "#F0F0E7", "static": "#EFF0EF", "date-table": "#E9EDEC",
              "selection": "#E0E6F2"},
    "dark": {"editor": "#141C2B", "band": "#223E47", "static": "#2A303C", "date-table": "#2B343F",
             "selection": "#27395A"},
    "viewer": {"edge": "#0C1420", "center": "#13213A"},
}
VIEWER_ROLES = ["comment", "function", "operator", "argument", "string", "number"]
# Pairs that can merge for a color-blind viewer unless their lightness differs
APART = [("comment", "function"), ("comment", "number"), ("function", "number"), ("operator", "argument")]


def rgb(hex_color):
    h = hex_color.lstrip("#")
    assert len(h) == 6, hex_color
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def luminance(hex_color):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def floor1(x):
    """Rounded down to one decimal, as the header table prints it."""
    return math.floor(x * 10 + 1e-9) / 10


def theme(name):
    styles = json.loads((ROOT / "styles" / f"code-{name}.theme").read_text(encoding="utf-8"))["text-styles"]
    return {role: styles[style]["text-color"].upper() for role, style in ROLES.items()}


def viewer():
    colors = {role: re.search(rf"--um-code-{role}:\s*(#[0-9A-Fa-f]{{6}});", CSS).group(1).upper() for role in VIEWER_ROLES}
    colors["plain"] = re.search(r"--um-phosphor:\s*(#[0-9A-Fa-f]{6});", CSS).group(1).upper()
    return colors


def palette(ground):
    return viewer() if ground == "viewer" else theme(ground)


def test_helpers():
    assert round(ratio("#000000", "#FFFFFF"), 2) == 21.0
    assert round(ratio("#F4EBD9", "#1B2A41"), 1) == 12.2      # cream on navy, as in the header
    assert floor1(4.59) == 4.5 and floor1(4.5) == 4.5 and floor1(12.999) == 12.9


@pytest.mark.parametrize("ground", ["light", "dark", "viewer"])
def test_every_role_color_is_readable_on_every_background(ground):
    colors = palette(ground)
    assert len(colors) == (7 if ground == "viewer" else 8)
    low = []
    for role, color in colors.items():
        for name, bg in GROUNDS[ground].items():
            r = ratio(color, bg)
            if r < AA:
                low.append((role, color, name, bg, round(r, 2)))
    assert low == [], low


@pytest.mark.parametrize("ground", ["light", "dark", "viewer"])
def test_roles_are_separated_by_lightness(ground):
    """Comment, function and number differ from each other in lightness, and
    so do operator and argument name: each pair by at least 1.3."""
    colors = palette(ground)
    close = [(a, colors[a], b, colors[b], round(ratio(colors[a], colors[b]), 3))
             for a, b in APART if ratio(colors[a], colors[b]) < SEPARATION]
    assert close == [], close
    # The comment is the quietest of its three on every ground (nearest the
    # background). On the dark grounds the function is the strongest; on the
    # light page the number is, because a teal dark enough to lead there
    # would read as the navy of plain names.
    def strength(role):
        return ratio(colors[role], GROUNDS[ground]["editor" if ground != "viewer" else "edge"])
    assert strength("comment") < min(strength("function"), strength("number")), ground
    if ground == "light":
        assert strength("function") < strength("number") and strength("operator") < strength("argument")
    else:
        assert strength("number") < strength("function") and strength("argument") < strength("operator")


def test_grounds_match_the_stylesheets():
    """The backgrounds listed above are the ones the pages use."""
    for name in ("light", "dark"):
        scss = (ROOT / "styles" / f"{name}.scss").read_text(encoding="utf-8")
        body_bg = re.search(r"\$body-bg:\s*(#[0-9a-fA-F]{6});", scss).group(1).upper()
        assert GROUNDS[name]["editor"] == body_bg, name
    # The selection colors are the ones the editor rules set, focused or not
    light = re.search(r"\nbody \.cm-editor \.cm-selectionBackground,\n"
                      r"body \.cm-editor\.cm-focused > \.cm-scroller > \.cm-selectionLayer \.cm-selectionBackground \{\s*"
                      r"background: (#[0-9A-Fa-f]{6});", CSS)
    dark = re.search(r"\nbody\.quarto-dark \.cm-editor \.cm-selectionBackground,\n"
                     r"body\.quarto-dark \.cm-editor\.cm-focused > \.cm-scroller > \.cm-selectionLayer \.cm-selectionBackground \{\s*"
                     r"background: (#[0-9A-Fa-f]{6});", CSS)
    assert light and dark
    assert light.group(1).upper() == GROUNDS["light"]["selection"]
    assert dark.group(1).upper() == GROUNDS["dark"]["selection"]
    # The viewer screen's gradient runs between the two listed colors
    screen = re.search(r"\.um-viewer-screen \{[^}]*\}", CSS).group(0)
    edge = re.search(r"--um-crt:\s*(#[0-9A-Fa-f]{6});", CSS).group(1).upper()
    assert f"radial-gradient(ellipse at center, {GROUNDS['viewer']['center']} 0%, var(--um-crt) 75%)" in screen
    assert edge == GROUNDS["viewer"]["edge"]


def test_band_is_the_blend_it_claims():
    """The current-line band is the page's primary color, 5% (light) or 20%
    (dark) strong, over the editor. While text is selected the band is
    switched off (see the rule in game.css), so it never sits on a selection."""
    for name, alpha in (("light", 0.05), ("dark", 0.2)):
        scss = (ROOT / "styles" / f"{name}.scss").read_text(encoding="utf-8")
        primary = rgb(re.search(r"\$primary:\s*(#[0-9a-fA-F]{6});", scss).group(1))
        under = rgb(GROUNDS[name]["editor"])
        blend = "#%02X%02X%02X" % tuple(int(p * alpha + u * (1 - alpha) + 0.5) for p, u in zip(primary, under))
        assert blend == GROUNDS[name]["band"], (name, blend)
    live = (ROOT / "_extensions" / "r-wasm" / "live" / "resources" / "live-runtime.css").read_text(encoding="utf-8")
    assert "--exercise-line-bg: rgba(var(--exercise-primary-rgb), .05)" in live
    assert "--exercise-line-bg: rgba(var(--exercise-primary-rgb), .2)" in live
    assert re.search(r"body \.cm-editor:has\(\.cm-selectionBackground\) \.cm-activeLine \{ background-color: transparent; \}", CSS)


# ---- the ratio table in the header of game.css ------------------------------
TABLES = {"light": ("Light page:", "Dark page:"), "dark": ("Dark page:", "Record Viewer screen (both themes):"),
          "viewer": ("Record Viewer screen (both themes):", "Exercise feedback")}


def table(ground):
    start, end = TABLES[ground]
    a = HEADER.index(" *   " + start)
    return HEADER[a:HEADER.index(end, a + len(start))]


def printed(ground, role):
    """(color, [ratios]) as the header table prints them for a role."""
    m = re.search(rf"{ROW[role]}[^#\n]*?(#[0-9A-Fa-f]{{6}}) [. ]*((?:\d+\.\d(?: +/ +)?)+)", table(ground))
    assert m, (ground, role)
    return m.group(1).upper(), [float(x) for x in re.findall(r"\d+\.\d", m.group(2))]


@pytest.mark.parametrize("ground", ["light", "dark", "viewer"])
def test_header_table_names_every_background(ground):
    head = table(ground).split("plain names")[0].upper()
    found = re.findall(r"#[0-9A-F]{6}", head)
    assert found == [bg for bg in GROUNDS[ground].values()], (ground, found)


@pytest.mark.parametrize("ground", ["light", "dark", "viewer"])
def test_header_table_matches_the_colors(ground):
    """Each row names the color in use and the ratio it really gives on each
    background, rounded down to one decimal."""
    colors = palette(ground)
    wrong = []
    for role, color in colors.items():
        shown_color, shown = printed(ground, role)
        want = [floor1(ratio(color, bg)) for bg in GROUNDS[ground].values()]
        if shown_color != color or shown != want:
            wrong.append((role, shown_color, shown, "should be", color, want))
    assert wrong == [], wrong


def test_header_table_states_the_separations():
    """The header lists the lightness separations; they are the real ones."""
    for ground in ("light", "dark"):
        colors = palette(ground)
        line = re.search(rf"lightness apart, {ground} page: ([^\n]*(?:\n \*      [^\n]*)?)", HEADER)
        assert line, ground
        shown = dict((f"{a} / {b}", float(v)) for a, b, v in
                     re.findall(r"(\w+) / (\w+) (\d\.\d\d)", line.group(1)))
        want = {f"{a} / {b}": math.floor(ratio(colors[a], colors[b]) * 100 + 1e-9) / 100 for a, b in APART}
        assert shown == want, (ground, shown, want)
