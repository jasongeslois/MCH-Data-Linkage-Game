"""R code is colored by role, the same way everywhere, and stays readable.

Three kinds of ground hold code: the light page, the dark page and the
Record Viewer screen (the same dark navy in both themes). On each one a role
(comment, function, string, number or constant, operator, argument name,
plain name) has one color, the roles can be told apart, and every color has
at least 4.5:1 contrast against the background actually behind it. Text that
is not R code (the vendor memo, printed output) stays one plain color.

Site tests: run `quarto render` first. Editors draw before webR is ready;
only the output test waits for webR (network access).
"""
import re

import pytest

from test_layout_polish import contrast, presenter, rgb

WEBR_READY_MS = 120_000
RUN_MS = 60_000
AA = 4.5
APART = 48            # RGB distance below which two colors read as the same one

# Highlighter classes by role: Pandoc's (static blocks) and CodeMirror's (editors)
ROLES = {
    "comment": {"co", "tok-comment"},
    "function": {"fu", "tok-function-variableName"},
    "string": {"st", "tok-string"},
    "number": {"dv", "fl", "cn", "tok-number", "tok-bool"},
    "operator": {"ot", "sc", "tok-definitionOperator", "tok-compareOperator", "tok-operator"},
    "argument": {"at", "tok-function-attributeName"},
    "keyword": {"cf", "kw", "tok-keyword", "tok-controlKeyword"},
    "plain": {"(plain)"},
}
ROLE_OF = {cls: role for role, classes in ROLES.items() for cls in classes}

# One representative block of each kind: (name, page, selector, ground)
EDITOR = ("editor", "/levels/level-1.html", "#step1 .cm-content", "page")
BLANKS = ("exercise editor with a blank", "/levels/level-1.html", "#step2 .cm-content", "page")
SOLUTION = ("Solution block", "/levels/level-5.html", ".exercise-solution pre.sourceCode", "page")
HINT = ("Hint block", "/levels/level-4.html", ".callout pre.sourceCode >> nth=-1", "page")
DATEFMT = ("worked example in the date table", "/levels/level-4.html", ".um-dateformats pre.sourceCode", "page")
SCRIPT = ("Sarah's script in the Record Viewer", "/levels/level-1.html", ".um-viewer pre.sourceCode", "viewer")
R_BLOCKS = [EDITOR, BLANKS, SOLUTION, HINT, DATEFMT, SCRIPT]
MEMO = ("/levels/level-4.html", ".um-viewer pre")

# Every run of text under a code block: its highlighter class, its color, and
# the backgrounds behind it. Translucent layers (the editor's current-line
# band) are blended down to the first solid color; a gradient (the viewer
# screen) gives each of its color stops, since text sits on all of them.
TOKENS_JS = r"""root => {
  const parse = s => { const m = s.match(/[\d.]+/g).map(Number); return m.length < 4 ? [...m.slice(0, 3), 1] : m; };
  const grounds = e => {
    const layers = []; let base = null;
    for (; e && !base; e = e.parentElement) {
      const cs = getComputedStyle(e);
      const c = parse(cs.backgroundColor);
      if (c[3] > 0 && c[3] < 1) layers.push(c);
      if (c[3] >= 1) base = [c.slice(0, 3)];
      else if (cs.backgroundImage.includes('gradient'))
        base = cs.backgroundImage.match(/rgba?\([^)]*\)/g).map(s => parse(s).slice(0, 3));
    }
    base = base || [[255, 255, 255]];
    return base.map(b => layers.reduceRight((under, l) => under.map((v, i) => l[i] * l[3] + v * (1 - l[3])), b)
      .map(v => Math.round(v)));
  };
  const out = {};
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    const chars = t.textContent.replace(/\s/g, '').length;
    if (!chars) continue;
    let cls = '(plain)';
    for (let x = t.parentElement; x && x !== root; x = x.parentElement)
      if (x.tagName === 'SPAN' && x.className && !x.id && !/^(cm-|um-)/.test(x.className)) { cls = x.className; break; }
    const cs = getComputedStyle(t.parentElement);
    for (const bg of grounds(t.parentElement)) {
      const key = [cls, cs.color, bg.join(',')].join('|');
      out[key] = out[key] || { cls, color: cs.color, bg, opacity: +cs.opacity, chars: 0, text: t.textContent.trim().slice(0, 30) };
      out[key].chars += chars;
    }
  }
  return Object.values(out);
}"""


def apart(a, b):
    return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b))) ** 0.5


def open_at(browser, site_url, path, scheme, pres=False):
    ctx = browser.new_context(color_scheme=scheme, viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(4000)
    if pres:
        presenter(page)
    page.goto(site_url + path)
    page.locator(".cm-editor").first.wait_for(timeout=WEBR_READY_MS)
    page.wait_for_timeout(500)          # let the highlighter finish its first pass
    assert page.evaluate("document.body.classList.contains('quarto-dark')") == (scheme == "dark")
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')") == pres
    return ctx, page


def tokens(page, selector):
    loc = page.locator(selector)
    assert loc.count() == 1, (selector, loc.count())
    toks = loc.evaluate(TOKENS_JS)
    assert toks, selector
    return toks


def check_readable(toks, where):
    for t in toks:
        assert t["opacity"] == 1, (where, t)     # faded by color only, so the measured contrast is real
        ratio = contrast(rgb(t["color"]), t["bg"])
        assert ratio >= AA, (where, t["cls"], t["color"], t["bg"], round(ratio, 2), t["text"])


def role_colors(toks, where):
    """role -> its one color in this block."""
    seen = {}
    for t in toks:
        role = ROLE_OF.get(t["cls"])
        assert role, (where, "a highlighter class with no role in this test", t)
        seen.setdefault(role, set()).add(t["color"])
    for role, colors in seen.items():
        assert len(colors) == 1, (where, role, colors)
    return {role: colors.pop() for role, colors in seen.items()}


@pytest.mark.parametrize("pres", [False, True], ids=["page", "presenter"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_r_code_is_multicolor_and_readable(browser, site_url, scheme, pres):
    """Each kind of R block shows at least three token colors besides the
    plain-name color, and every color passes 4.5:1 on its real background."""
    by_page = {}
    for block in R_BLOCKS:
        by_page.setdefault(block[1], []).append(block)
    for path, blocks in by_page.items():
        ctx, page = open_at(browser, site_url, path, scheme, pres)
        try:
            for name, _, selector, _ in blocks:
                where = (scheme, "presenter" if pres else "page", name)
                toks = tokens(page, selector)
                check_readable(toks, where)
                colors = role_colors(toks, where)
                plain = colors.pop("plain")
                assert len(set(colors.values())) >= 3, (where, colors)
                for role, color in colors.items():
                    assert apart(color, plain) >= APART, (where, role, color, "reads as the plain-name color", plain)
        finally:
            ctx.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_roles_keep_one_color_per_ground(browser, site_url, scheme):
    """The same role has the same color in every block on the same kind of
    background, and the main roles can be told apart from each other."""
    found = {"page": {}, "viewer": {}}
    by_page = {}
    for block in R_BLOCKS:
        by_page.setdefault(block[1], []).append(block)
    for path, blocks in by_page.items():
        ctx, page = open_at(browser, site_url, path, scheme)
        try:
            for name, _, selector, ground in blocks:
                for role, color in role_colors(tokens(page, selector), name).items():
                    found[ground].setdefault(role, {})[name] = color
        finally:
            ctx.close()
    for ground, roles in found.items():
        for role, where in roles.items():
            assert len(set(where.values())) == 1, (scheme, ground, role, where)
        palette = {role: next(iter(where.values())) for role, where in roles.items()}
        main = ["plain", "comment", "function", "string", "number", "operator", "argument"]
        assert set(main) <= set(palette), (scheme, ground, sorted(palette))
        for i, a in enumerate(main):
            for b in main[i + 1:]:
                assert apart(palette[a], palette[b]) >= APART, (scheme, ground, a, palette[a], b, palette[b])
        # A keyword shares the argument-name color; bold weight is what marks it
        if "keyword" in palette:
            assert palette["keyword"] == palette["argument"], (scheme, ground, palette)


def test_viewer_palette_is_the_same_in_both_themes(browser, site_url):
    """The Record Viewer screen is the same dark navy in light and dark mode,
    so the script on it keeps one set of colors."""
    seen = []
    for scheme in ("light", "dark"):
        ctx, page = open_at(browser, site_url, SCRIPT[1], scheme)
        try:
            seen.append(role_colors(tokens(page, SCRIPT[2]), scheme))
        finally:
            ctx.close()
    assert seen[0] == seen[1]


def test_keywords_are_bold_and_blanks_are_plain(browser, site_url):
    """Color is never the only signal: a keyword is also bold, and an
    exercise blank is plain underscores in the plain-name color."""
    ctx, page = open_at(browser, site_url, "/levels/level-5.html", "dark")
    try:
        kw = page.locator(".exercise-solution pre.sourceCode span.cf").first
        assert kw.inner_text() == "function"
        assert int(kw.evaluate("n => getComputedStyle(n).fontWeight")) >= 600
        ed_kw = page.locator("#step1 .cm-content span.tok-keyword").first
        assert ed_kw.inner_text() == "function"
        assert int(ed_kw.evaluate("n => getComputedStyle(n).fontWeight")) >= 600
    finally:
        ctx.close()
    ctx, page = open_at(browser, site_url, "/levels/level-1.html", "dark")
    try:
        # cmView is a CodeMirror internal: if a quarto-live update changes it, this fails loudly
        code = page.locator("#step2 .cm-content").evaluate("n => n.cmView.view.state.doc.toString()")
        assert re.search(r"is\.na\(_{3,}\)", code), code
        # In the editor the blank sits in a text run with no token class of its own
        holders = page.locator("#step2 .cm-content").evaluate("""root => {
          const out = []; const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          for (let t = walk.nextNode(); t; t = walk.nextNode())
            if (/_{3,}/.test(t.textContent) && !t.parentElement.closest('.tok-comment'))
              out.push({ cls: t.parentElement.className, color: getComputedStyle(t.parentElement).color });
          return out; }""")
        assert len(holders) == 1 and holders[0]["cls"] == "cm-line", holders
        plain = role_colors(tokens(page, "#step2 .cm-content"), "step 2")["plain"]
        assert holders[0]["color"] == plain, (holders, plain)
    finally:
        ctx.close()


def test_editor_colors_follow_the_page_theme(browser, site_url):
    """The page follows the system color scheme. When it changes while a
    level is open, the editors and the static blocks change with it."""
    ctx, page = open_at(browser, site_url, "/levels/level-1.html", "light")
    try:
        before = {sel: role_colors(tokens(page, sel), sel) for sel in (EDITOR[2], ".exercise-solution pre.sourceCode")}
        page.emulate_media(color_scheme="dark")
        page.wait_for_function("document.body.classList.contains('quarto-dark')", timeout=10_000)
        page.wait_for_timeout(500)
        for sel, light in before.items():
            toks = tokens(page, sel)
            check_readable(toks, ("after the switch to dark", sel))
            dark = role_colors(toks, sel)
            for role in light:
                assert dark[role] != light[role], (sel, role, dark[role])
    finally:
        ctx.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_memo_stays_plain_text(browser, site_url, scheme):
    """The vendor memo is a text file, not R code: one color, no token
    colors, and readable on the viewer screen."""
    ctx, page = open_at(browser, site_url, MEMO[0], scheme)
    try:
        toks = tokens(page, MEMO[1])
        assert {t["cls"] for t in toks} == {"(plain)"}, toks
        assert len({t["color"] for t in toks}) == 1, toks
        check_readable(toks, (scheme, "vendor memo"))
        assert page.locator(MEMO[1] + " span[class]:not(.um-circle)").count() == 0
    finally:
        ctx.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_printed_output_is_plain_and_readable(browser, site_url, scheme):
    """Printed output and an R error message are text, not code: no token
    colors, and readable in both themes."""
    ctx, page = open_at(browser, site_url, "/levels/level-1.html", scheme)
    try:
        page.locator("#look .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=WEBR_READY_MS)
        page.locator("#look .exercise-editor-btn-run-code").click()
        out = page.locator("#look .cell-output-container pre").first
        out.wait_for(timeout=RUN_MS)
        assert "Rows:" in out.inner_text()
        toks = out.evaluate(TOKENS_JS)
        assert len({t["color"] for t in toks}) == 1, toks
        assert not any(t["cls"] in ROLE_OF and t["cls"] != "(plain)" for t in toks), toks
        check_readable(toks, (scheme, "printed output"))
        # The untouched exercise still has its blank, so running it prints R's error
        page.locator("#step2 .exercise-editor-btn-run-code").click()
        err = page.locator("#step2 .cell-output-container pre").first
        err.wait_for(timeout=RUN_MS)
        assert "Error" in err.inner_text()
        toks = err.evaluate(TOKENS_JS)
        assert len({t["color"] for t in toks}) == 1, toks
        check_readable(toks, (scheme, "error message"))
    finally:
        ctx.close()


# ---------------------------------------------------------- selected text ----
# The editors draw their own selection: boxes on a layer behind the text
# (.cm-selectionBackground), not the browser's highlight. A line's own
# background (the translucent current-line band) sits over that layer, so the
# ground behind a selected token is the line's layers blended over the box.
SELECTED_JS = r"""root => {
  const parse = s => { const m = s.match(/[\d.]+/g).map(Number); return m.length < 4 ? [...m.slice(0, 3), 1] : m; };
  const ed = root.closest('.cm-editor');
  const boxes = Array.from(ed.querySelectorAll('.cm-selectionBackground'));
  const fills = Array.from(new Set(boxes.map(b => getComputedStyle(b).backgroundColor)));
  const out = { boxes: boxes.length, fills, editor: getComputedStyle(ed).backgroundColor,
                focused: ed.classList.contains('cm-focused'), tokens: [],
                outline: boxes.length ? (c => ({ style: c.outlineStyle, width: parseFloat(c.outlineWidth), color: c.outlineColor }))
                  (getComputedStyle(boxes[0])) : null };
  if (fills.length !== 1) return out;
  const fill = parse(fills[0]);
  out.fillAlpha = fill[3];
  const seen = {};
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    if (!t.textContent.trim()) continue;
    const layers = [];
    for (let e = t.parentElement; e && e !== root; e = e.parentElement) {
      const c = parse(getComputedStyle(e).backgroundColor);
      if (c[3] > 0) layers.push(c);
    }
    const bg = layers.reduceRight((under, l) => under.map((v, i) => l[i] * l[3] + v * (1 - l[3])), fill.slice(0, 3))
      .map(v => Math.round(v));
    const cs = getComputedStyle(t.parentElement);
    let cls = '(plain)';
    for (let x = t.parentElement; x && x !== root; x = x.parentElement)
      if (x.tagName === 'SPAN' && x.className && !/^(cm-|um-)/.test(x.className)) { cls = x.className; break; }
    const key = [cls, cs.color, bg.join(',')].join('|');
    if (!seen[key]) { seen[key] = { cls, color: cs.color, bg, opacity: +cs.opacity, text: t.textContent.trim().slice(0, 30) };
      out.tokens.push(seen[key]); }
  }
  return out;
}"""


def check_selection(sel, where):
    """Every selected token is readable on the selection, and the selection
    itself can be seen: its fill is not the editor's background, and it has
    an outline with 3:1 against both the editor and the fill."""
    assert sel["boxes"] >= 1, (where, sel["boxes"])
    assert len(sel["fills"]) == 1 and sel["fillAlpha"] == 1, (where, sel["fills"])
    fill, editor = rgb(sel["fills"][0]), rgb(sel["editor"])
    assert fill != editor, (where, fill)
    line = sel["outline"]
    assert line["style"] == "solid" and line["width"] >= 1, (where, line)
    assert contrast(rgb(line["color"]), editor) >= 3, (where, line, "outline on the editor")
    assert contrast(rgb(line["color"]), fill) >= 3, (where, line, "outline on the fill")
    roles = set()
    assert sel["tokens"], where
    for t in sel["tokens"]:
        assert t["opacity"] == 1, (where, t)
        ratio = contrast(rgb(t["color"]), t["bg"])
        assert ratio >= AA, (where, t["cls"], t["color"], t["bg"], round(ratio, 2), t["text"])
        roles.add(ROLE_OF.get(t["cls"]))
    return roles


@pytest.mark.parametrize("pres", [False, True], ids=["page", "presenter"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_selected_code_is_readable(browser, site_url, scheme, pres):
    """Select code in an editor (all of it, then a drag across a few lines,
    as a presenter pointing at lines would): every token color keeps 4.5:1
    on the selection behind it, with the editor focused and after focus
    moves away."""
    ctx, page = open_at(browser, site_url, "/levels/level-1.html", scheme, pres)
    try:
        content = page.locator("#step1 .cm-content")
        content.click()
        page.keyboard.press("Control+a")
        page.wait_for_timeout(300)
        sel = content.evaluate(SELECTED_JS)
        assert sel["focused"]
        roles = check_selection(sel, (scheme, "all selected, focused"))
        assert {"plain", "comment", "function", "string", "number", "operator", "argument"} <= roles, roles
        focused_fill = sel["fills"]
        # Focus moves away: the selection stays drawn, and stays readable
        page.locator("#step1 .exercise-editor-btn-run-code").focus()
        page.wait_for_timeout(300)
        sel = content.evaluate(SELECTED_JS)
        assert not sel["focused"]
        check_selection(sel, (scheme, "all selected, not focused"))
        assert sel["fills"] == focused_fill
        # A drag across lines 5 to 13 (the line the drag ends on is the current line)
        lines = page.locator("#step1 .cm-line")
        lines.first.click()                 # drop the selection first: a drag that starts on selected text moves it
        assert page.locator("#step1 .cm-selectionBackground").count() == 0
        a, b = lines.nth(4).bounding_box(), lines.nth(12).bounding_box()
        page.mouse.move(a["x"] + 4, a["y"] + a["height"] / 2)
        page.mouse.down()
        page.mouse.move(b["x"] + 200, b["y"] + b["height"] / 2, steps=8)
        page.mouse.up()
        page.wait_for_timeout(300)
        sel = content.evaluate(SELECTED_JS)
        assert sel["focused"] and page.locator("#step1 .cm-activeLine").count() == 1
        selected = page.evaluate("""() => { const v = document.querySelector('#step1 .cm-content').cmView.view;
          const r = v.state.selection.main; return v.state.doc.lineAt(r.to).number - v.state.doc.lineAt(r.from).number; }""")
        assert selected >= 7, selected
        check_selection(sel, (scheme, "dragged"))
        # With nothing selected the current-line band is back
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(200)
        assert page.locator("#step1 .cm-selectionBackground").count() == 0
        band = page.locator("#step1 .cm-activeLine").evaluate("n => getComputedStyle(n).backgroundColor")
        assert not band.endswith(", 0)") and band != "transparent", band
    finally:
        ctx.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_other_matches_of_a_selected_word_are_outlined_not_filled(browser, site_url, scheme):
    """Double-click a word: the editor marks its other occurrences. The mark
    is an outline, never a fill, so the token colors keep their contrast."""
    ctx, page = open_at(browser, site_url, "/levels/level-1.html", scheme)
    try:
        content = page.locator("#step1 .cm-content")
        first = content.locator(".cm-line").first          # "births <- load_case_file(...)"
        assert first.inner_text().startswith("births ")
        box = first.bounding_box()
        page.mouse.dblclick(box["x"] + 14, box["y"] + box["height"] / 2)
        page.wait_for_timeout(400)
        marks = content.locator(".cm-selectionMatch")
        assert marks.count() >= 2
        editor = rgb(page.locator("#step1 .cm-editor").evaluate("n => getComputedStyle(n).backgroundColor"))
        for look in marks.evaluate_all("""ns => ns.map(n => { const c = getComputedStyle(n);
            return { text: n.textContent, bg: c.backgroundColor, style: c.outlineStyle,
                     width: parseFloat(c.outlineWidth), color: c.outlineColor }; })"""):
            assert look["text"] == "births"
            assert look["bg"].endswith(", 0)") or look["bg"] == "transparent", look
            assert look["style"] == "solid" and look["width"] >= 1, look
            assert contrast(rgb(look["color"]), editor) >= 3, look
        check_readable(tokens(page, "#step1 .cm-content"), (scheme, "with selection matches"))
        check_selection(content.evaluate(SELECTED_JS), (scheme, "the double-clicked word"))
    finally:
        ctx.close()
