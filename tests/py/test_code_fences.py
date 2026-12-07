"""Every fenced block declares what it holds, so Quarto highlights R code
and nothing is left to guesswork (no rendering needed).

The rule is on the fence itself: its info string is `{webr}`, `r` or `{r}`
(R code, highlighted), `{=html}` (raw page markup, never shown as code), or
it is listed in OTHER_FENCES with the reason. A bare fence (no info string)
is never allowed: Quarto would show it uncolored.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = [ROOT / "index.qmd", ROOT / "ending.qmd"] + sorted((ROOT / "levels").glob("level-*.qmd"))

R_FENCES = {"r", "{r}", "{webr}"}
ALLOWED_FENCES = R_FENCES | {"{=html}"}
# Any other info string: (page, info string) -> reason. None today.
OTHER_FENCES = {}
FENCE = re.compile(r"^\s*(`{3,})\s*(.*?)\s*$")

# R cells that are shown as plain text on purpose: (page, first two body
# lines) -> reason.
PLAIN_ON_PURPOSE = {
    ("levels/level-4.qmd", "#| eval: false\n#| lang: text"):
        "The vendor memo is a text file shown in the Record Viewer, not R code; "
        "its cell says `lang: text` so no highlighter colors it.",
}


def fenced_blocks(text, name="(text)"):
    """(info string, body lines, 1-based line of the opening fence) for each block."""
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = FENCE.match(lines[i])
        if not m:
            i += 1
            continue
        ticks, info = m.groups()
        j = i + 1
        while j < len(lines) and not re.match(rf"^\s*{ticks}`*\s*$", lines[j]):
            j += 1
        assert j < len(lines), f"{name}:{i + 1} fence never closes"
        yield info, lines[i + 1:j], i + 1
        i = j + 1


def page_blocks(path):
    return fenced_blocks(path.read_text(encoding="utf-8"), path.name)


def undeclared(text, page="(text)", other=None):
    """Fences whose info string is neither allowed nor listed with a reason."""
    other = OTHER_FENCES if other is None else other
    return [f"{page}:{line} fence `{info or '(none)'}`" for info, _, line in fenced_blocks(text, page)
            if info not in ALLOWED_FENCES and not (other.get((page, info)) or "").strip()]


def _key(path, body):
    return (path.relative_to(ROOT).as_posix(), "\n".join(body[:2]))


def test_pages_and_blocks_found():
    assert len(PAGES) == 7
    blocks = [b for p in PAGES for b in page_blocks(p)]
    assert len(blocks) >= 50, len(blocks)
    assert sum(info in R_FENCES for info, _, _ in blocks) >= 50


def test_the_rule_catches_a_bare_or_unknown_fence():
    sample = "\n".join(["```r", "x <- 1", "```", "", "```", "filter(births, year == 2025)", "```", "",
                        "```{webr}", "x", "```", "", "```{=html}", "<br>", "```", "",
                        "```python", "x = 1", "```", "", "````{r}", "```", "````", "", "```text", "a memo", "```"])
    assert undeclared(sample, "p.qmd") == ["p.qmd:5 fence `(none)`", "p.qmd:17 fence `python`", "p.qmd:25 fence `text`"]
    # A listed fence passes only with a reason
    assert undeclared(sample, "p.qmd", {("p.qmd", "text"): "A memo, shown plain."}) == \
        ["p.qmd:5 fence `(none)`", "p.qmd:17 fence `python`"]
    assert len(undeclared(sample, "p.qmd", {("p.qmd", "text"): "  "})) == 3


def test_every_fence_declares_what_it_holds():
    missing = []
    for page in PAGES:
        missing += undeclared(page.read_text(encoding="utf-8"), page.relative_to(ROOT).as_posix())
    assert missing == [], "A fence with no allowed info string:\n" + "\n".join(missing)
    # Nothing stale in the list of exceptions
    used = {(p.relative_to(ROOT).as_posix(), info) for p in PAGES for info, _, _ in page_blocks(p)}
    assert set(OTHER_FENCES) <= used, set(OTHER_FENCES) - used


def test_r_cells_marked_as_text_are_listed():
    """A {r} or {webr} cell that sets `lang:` to something else is shown
    without R highlighting; each one must be listed above with its reason."""
    found = set()
    for page in PAGES:
        for info, body, line in page_blocks(page):
            langs = [l.split(":", 1)[1].strip() for l in body if l.startswith("#| lang:")]
            if info in ("{r}", "{webr}") and langs and langs[0] != "r":
                found.add(_key(page, body))
    assert found == set(PLAIN_ON_PURPOSE), (found, set(PLAIN_ON_PURPOSE))
    assert all(reason.strip() for reason in PLAIN_ON_PURPOSE.values())


# ---------------------------------------------------------------------------
# The Record Viewer screen is dark in both themes, so game.css carries its own
# copy of the dark page's code colors. The two must not drift apart.
# ---------------------------------------------------------------------------

VIEWER_ROLES = {"comment": "Comment", "function": "Function", "operator": "Operator",
                "argument": "Attribute", "string": "String", "number": "DecVal"}
# Token styles that must share one color, per role
SAME_COLOR = [("Comment", "Documentation"), ("Function", "BuiltIn"),
              ("Operator", "Other", "SpecialChar"), ("Attribute", "Keyword", "ControlFlow"),
              ("String", "Char", "SpecialString"), ("DecVal", "Float", "Constant"),
              ("Normal", "Variable")]


def _theme(name):
    import json
    return json.loads((ROOT / "styles" / f"code-{name}.theme").read_text(encoding="utf-8"))["text-styles"]


def test_quarto_uses_the_code_themes():
    text = (ROOT / "_quarto.yml").read_text(encoding="utf-8")
    assert re.search(r"highlight-style:\s*\n\s+light: styles/code-light\.theme\s*\n\s+dark: styles/code-dark\.theme", text)


def test_each_role_has_one_color_in_each_theme():
    for name in ("light", "dark"):
        styles = _theme(name)
        for group in SAME_COLOR:
            assert len({styles[s]["text-color"] for s in group}) == 1, (name, group)
        roles = [styles[g[0]]["text-color"].upper() for g in SAME_COLOR]
        assert len(set(roles)) == len(roles), (name, roles)
        # A keyword shares the argument-name color, so bold tells it apart
        assert styles["Keyword"]["bold"] and styles["ControlFlow"]["bold"], name
        assert not styles["Attribute"]["bold"], name


def test_viewer_colors_match_the_dark_theme():
    css = (ROOT / "game" / "game.css").read_text(encoding="utf-8")
    dark = _theme("dark")
    for role, style in VIEWER_ROLES.items():
        m = re.search(rf"--um-code-{role}:\s*(#[0-9A-Fa-f]{{6}});", css)
        assert m, role
        assert m.group(1).upper() == dark[style]["text-color"].upper(), role
