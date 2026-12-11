"""The three teaching pictures on the engine fixture: the births bar sketch
(.um-flow), the key comparison (.um-keycompare) and one birth, two stays
(.um-fanout)."""
import pytest
from test_layout_polish import contrast, rgb

FIXTURE = "/tests/fixtures/engine.html"
NAVY = [27, 42, 65]          # --um-console #1B2A41
SCREEN = [12, 20, 32]        # Record Viewer screen #0C1420
SCREEN_CENTER = [19, 33, 58] # its lighter center #13213A

BG_JS = """n => { for (let e = n; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor;
  if (!/rgba\\(.*, 0\\)$/.test(c) && c !== 'transparent') return c; } return 'rgb(255, 255, 255)'; }"""
MOVING_JS = """sel => Array.from(document.querySelectorAll(sel + ', ' + sel + ' *')).filter(n => {
  const cs = getComputedStyle(n);
  const anim = cs.animationName !== 'none' && parseFloat(cs.animationDuration) > 0.01;
  const trans = cs.transitionDuration.split(',').some(d => parseFloat(d) > 0.01);
  return anim || trans; }).length"""


def open_fixture(page, base_url, sel):
    page.goto(base_url + FIXTURE)
    page.wait_for_selector(sel + ".is-ready")
    return page.locator(sel)


# ------------------------------------------------------------------ flow ----
def test_flow_structure(page, base_url):
    flow = open_fixture(page, base_url, "#flow")
    assert flow.get_attribute("role") == "figure"
    assert "Sketch, not to scale" in flow.get_attribute("aria-label")
    assert "Sketch, not to scale" in flow.locator(".um-flow-caption").inner_text()
    rows = flow.locator(".um-flow-row")
    assert rows.count() == 2
    assert [rows.nth(i).locator(".um-flow-year").inner_text() for i in range(2)] == ["2024", "2025"]
    for i in range(2):
        track = rows.nth(i).locator(".um-flow-track")
        assert track.get_attribute("aria-hidden") == "true"
        assert track.locator(".um-flow-seg").count() == 3
    # The widths come from the page source, in order: SMM, linked, not linked
    widths = rows.nth(1).locator(".um-flow-seg").evaluate_all("ns => ns.map(n => n.getBoundingClientRect().width)")
    total = sum(widths)
    assert abs(widths[2] / total - 0.50) < 0.02, widths
    assert widths[0] < widths[1] and widths[0] < widths[2], widths
    # Legend: three named entries, in the bar's order
    legend = [t.strip() for t in flow.locator(".um-flow-legend li").all_inner_texts()]
    assert legend == ["Linked, SMM found", "Linked, no SMM", 'Not linked, so counted as "no SMM"'], legend
    assert flow.locator(".um-take").inner_text() == "The point: the striped births were not found."
    assert "%" not in flow.inner_text()


def test_flow_text_equivalent(page, base_url):
    """Screen readers get each bar's sentence; the drawn bar is hidden from them."""
    flow = open_fixture(page, base_url, "#flow")
    rows = flow.locator(".um-flow-row")
    assert "Nearly every birth linked to a stay." in rows.nth(0).text_content()
    desc = rows.nth(1).locator(".um-flow-desc")
    assert desc.text_content().strip() == "Many births found no stay."
    assert desc.evaluate("n => !n.closest('[aria-hidden=true]')")
    assert "visually-hidden" in desc.get_attribute("class")


def test_flow_not_color_only(page, base_url):
    """Not linked is striped, SMM carries its name, and segments are divided."""
    flow = open_fixture(page, base_url, "#flow")
    row = flow.locator(".um-flow-row").nth(1)
    assert "repeating-linear-gradient" in row.locator(".um-flow-lost").evaluate("n => getComputedStyle(n).backgroundImage")
    assert row.locator(".um-flow-ok").evaluate("n => getComputedStyle(n).backgroundImage") == "none"
    assert row.locator(".um-flow-smm").inner_text().strip() == "SMM"
    swatch = flow.locator(".um-flow-legend li").nth(2).locator(".um-flow-swatch")
    assert "repeating-linear-gradient" in swatch.evaluate("n => getComputedStyle(n).backgroundImage")
    assert swatch.get_attribute("aria-hidden") == "true"


SMM_SEGS_JS = """ns => ns.map(n => { const t = n.querySelector('.um-flow-seg-text');
  return { w: n.getBoundingClientRect().width, label: !!t && t.getClientRects().length > 0,
           clipped: n.scrollWidth > n.clientWidth }; })"""


def check_draft_smm_is_narrower(flow, draft_row=1):
    """The picture's own sentence: a smaller share of births had SMM found in
    the draft year. Its amber segment is drawn half as wide as 2024's, at
    every window width, and a label never spills out of its segment."""
    segs = flow.locator(".um-flow-seg.um-flow-smm").evaluate_all(SMM_SEGS_JS)
    assert len(segs) >= 2
    assert segs[draft_row]["w"] > 0
    assert segs[draft_row]["w"] <= 0.6 * segs[0]["w"], segs
    for seg in segs:
        assert not (seg["label"] and seg["clipped"]), segs
    return segs


@pytest.mark.parametrize("width,pres", [(1280, False), (1280, True), (600, False), (400, False), (400, True)])
def test_flow_draft_smm_segment_is_narrower(browser, base_url, width, pres):
    ctx = browser.new_context(viewport={"width": width, "height": 800})
    try:
        page = ctx.new_page()
        if pres:
            page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
        flow = open_fixture(page, base_url, "#flow")
        segs = check_draft_smm_is_narrower(flow)
        if width <= 600:               # no room for the label: the legend names the color
            assert not any(seg["label"] for seg in segs), segs
            legend = flow.locator(".um-flow-legend li").first
            assert legend.is_visible() and legend.inner_text().strip() == "Linked, SMM found"
    finally:
        ctx.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_flow_contrast(browser, base_url, scheme):
    ctx = browser.new_context(color_scheme=scheme)
    try:
        page = ctx.new_page()
        flow = open_fixture(page, base_url, "#flow")
        assert rgb(flow.evaluate("n => getComputedStyle(n).backgroundColor")) == NAVY
        for sel in [".um-flow-caption", ".um-flow-year", ".um-flow-legend li", ".um-take", ".um-take strong",
                    ".um-flow-smm", ".um-flow-ok"]:
            n = flow.locator(sel).first
            c = contrast(rgb(n.evaluate("n => getComputedStyle(n).color")), rgb(n.evaluate(BG_JS)))
            assert c >= 4.5, (sel, c)
        for sel in [".um-flow-smm", ".um-flow-ok"]:      # fills against the panel
            fill = rgb(flow.locator(sel).first.evaluate("n => getComputedStyle(n).backgroundColor"))
            assert contrast(fill, NAVY) >= 3, sel
    finally:
        ctx.close()


# ----------------------------------------------------------- keycompare ----
def test_keycompare_characters(page, base_url):
    kc = open_fixture(page, base_url, "#keycompare")
    rows = kc.locator(".um-kc-chars .um-kc-row")
    assert rows.count() == 2
    assert rows.nth(0).locator(".um-kc-who").inner_text() == "Birth registry"
    top = rows.nth(0).locator(".um-kc-cell")
    low = rows.nth(1).locator(".um-kc-cell")
    assert top.count() == 14 and low.count() == 14
    assert "".join(top.all_text_contents()) == "MRN-H05-001234"
    only = [i for i in range(14) if "is-only" in top.nth(i).get_attribute("class")]
    gaps = [i for i in range(14) if "is-gap" in low.nth(i).get_attribute("class")]
    assert only == [0, 1, 2, 3, 8, 9]
    assert gaps == only
    assert "".join(low.nth(i).text_content() for i in range(14) if i not in gaps) == "H05-1234"
    # Not color alone: a solid, thicker border on the extra characters, a
    # dashed empty box where the other side has nothing
    style = "n => { const c = getComputedStyle(n); return [c.borderTopStyle, parseFloat(c.borderTopWidth)]; }"
    assert top.nth(0).evaluate(style) == ["solid", 2]
    assert top.nth(4).evaluate(style) == ["solid", 1]
    assert low.nth(0).evaluate(style)[0] == "dashed"
    assert low.nth(0).text_content().strip() == ""


def test_keycompare_date_parts(page, base_url):
    kc = open_fixture(page, base_url, "#keycompare")
    rows = kc.locator(".um-kc-parts .um-kc-row:not(.um-kc-key)")
    assert rows.count() == 2

    def chips(row):
        return row.locator(".um-kc-chip").evaluate_all(
            "ns => ns.map(n => [n.textContent, n.className.replace('um-kc-chip', '').trim()])")
    # Each chip shows a letter for its part before the digits, so month and
    # day are told apart without the colors: "Y 1991", "M 03", "D 07"
    assert chips(rows.nth(0)) == [["Y1991", "um-kc-year"], ["M03", "um-kc-month"], ["D07", "um-kc-day"]]
    assert chips(rows.nth(1)) == [["M03", "um-kc-month"], ["D07", "um-kc-day"], ["Y1991", "um-kc-year"]]
    assert rows.nth(1).locator(".um-kc-date").text_content() == "M03/D07/Y1991"
    assert rows.nth(1).locator(".um-kc-digits, .um-kc-sep").all_text_contents() == ["03", "/", "07", "/", "1991"]
    key = kc.locator(".um-kc-key")
    assert chips(key) == [["Yyear", "um-kc-year"], ["Mmonth", "um-kc-month"], ["Dday", "um-kc-day"]]
    colors = key.locator(".um-kc-chip").evaluate_all("ns => ns.map(n => getComputedStyle(n).backgroundColor)")
    assert len(set(colors)) == 3
    # The letter is shown (not hidden text), readable on its chip, and set
    # off from what follows it
    for chip in kc.locator(".um-kc-parts .um-kc-chip").all():
        letter = chip.locator(".um-kc-letter")
        assert letter.count() == 1 and letter.is_visible()
        assert letter.inner_text().strip() in ("Y", "M", "D")
        assert chip.inner_text().strip().startswith(letter.inner_text().strip())
        assert "visually-hidden" not in (letter.get_attribute("class") or "")
        look = letter.evaluate("""n => { const c = getComputedStyle(n), p = getComputedStyle(n.parentElement);
          return { ink: c.color, bg: p.backgroundColor, size: parseFloat(c.fontSize), op: +c.opacity,
                   gap: n.nextElementSibling.getBoundingClientRect().left - n.getBoundingClientRect().right }; }""")
        assert look["op"] == 1 and look["size"] >= 11, look
        assert contrast(rgb(look["ink"]), rgb(look["bg"])) >= 4.5, look
        assert look["gap"] >= 2, look


def test_keycompare_text_equivalent(page, base_url):
    """The drawn rows are hidden from screen readers; the plain lists and a
    sentence naming the extra characters (and how they are marked) stay."""
    kc = open_fixture(page, base_url, "#keycompare")
    assert kc.locator(".um-kc-row").count() == 5
    assert kc.locator(".um-kc-row:not([aria-hidden=true])").count() == 0
    lists = kc.locator(".visually-hidden ul")
    assert lists.count() == 2
    assert "Birth registry: MRN-H05-001234" in lists.nth(0).text_content()
    assert "AHDS discharge: 03/07/1991 (month, day, year)" in lists.nth(1).text_content()
    note = kc.locator(".um-kc-chars .um-kc-note").text_content()
    assert "Only in the Birth registry value: “MRN-” and “00”." in note
    assert "solid orange border" in note and "dashed" in note
    assert kc.locator(".um-kc-sub").all_inner_texts() == ["Record number", "Date of birth"]
    assert kc.locator(".um-take").inner_text() == "The point: a join compares the text exactly."


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_keycompare_contrast(browser, base_url, scheme):
    """Checked inside a viewer, where the level page shows it."""
    ctx = browser.new_context(color_scheme=scheme)
    try:
        page = ctx.new_page()
        kc = open_fixture(page, base_url, "#keycompare")
        assert kc.evaluate("n => !!n.closest('.um-viewer-screen')")
        for sel in [".um-kc-who", ".um-kc-sub", ".um-kc-cell", ".um-kc-cell.is-only", ".um-kc-sep",
                    ".um-kc-year", ".um-kc-month", ".um-kc-day", ".um-take", ".um-take strong"]:
            n = kc.locator(sel).first
            ink = rgb(n.evaluate("n => getComputedStyle(n).color"))
            own = n.evaluate("n => getComputedStyle(n).backgroundColor")
            # A chip has its own fill; everything else sits on the screen,
            # whose gradient runs from the center color to the edge color
            grounds = [SCREEN, SCREEN_CENTER] if own.endswith(", 0)") or own == "transparent" else [rgb(own)]
            for ground in grounds:
                assert contrast(ink, ground) >= 4.5, (sel, ground)
        for sel in [".um-kc-cell", ".um-kc-cell.is-only", ".um-kc-cell.is-gap"]:   # box borders
            edge = rgb(kc.locator(sel).first.evaluate("n => getComputedStyle(n).borderTopColor"))
            assert contrast(edge, SCREEN) >= 3 and contrast(edge, SCREEN_CENTER) >= 3, sel
    finally:
        ctx.close()


def test_keycompare_fits_400(browser, base_url):
    ctx = browser.new_context(viewport={"width": 400, "height": 800})
    try:
        page = ctx.new_page()
        kc = open_fixture(page, base_url, "#keycompare")
        box = kc.bounding_box()
        for c in kc.locator(".um-kc-cell").all():
            b = c.bounding_box()
            assert b["x"] >= box["x"] - 0.5 and b["x"] + b["width"] <= box["x"] + box["width"] + 0.5, b
    finally:
        ctx.close()


# --------------------------------------------------------------- fanout ----
OFF_COUNT = "1 birth went in. 2 rows came out."
ON_COUNT = "1 birth went in. 1 row came out."


def fanout_state(fan):
    return {"pressed": fan.locator(".um-fanout-toggle").get_attribute("aria-pressed"),
            "count": fan.locator(".um-fanout-count").inner_text(),
            "rows": fan.locator("tbody tr:visible").count(),
            "take": fan.locator(".um-take:visible").all_inner_texts()}


def test_fanout_structure(page, base_url):
    fan = open_fixture(page, base_url, "#fanout")
    assert fan.get_attribute("role") == "group"
    assert fan.get_attribute("aria-label") == "One birth, two stays"
    drawn = fan.locator(".um-fan")
    assert drawn.get_attribute("aria-hidden") == "true"
    assert drawn.locator(".um-fan-birth").count() == 1
    stays = drawn.locator(".um-fan-stay")
    assert stays.count() == 2
    assert "Delivery stay" in stays.nth(0).inner_text()
    assert "Antepartum stay" in stays.nth(1).inner_text()
    assert "is-extra" in stays.nth(1).get_attribute("class")
    assert drawn.locator("svg path").count() == 2
    # The joined rows stay a real table that screen readers can read
    table = fan.locator("table")
    assert table.evaluate("t => !t.closest('[aria-hidden=true]')")
    assert table.locator("caption").text_content() == "Rows after the join"
    assert table.locator("th").all_inner_texts() == ["Birth", "Stay", "Counted as"]
    btn = fan.locator("button.um-fanout-toggle")
    assert btn.inner_text().strip().endswith("Keep delivery stays only")
    assert fan.locator(".um-fanout-count").evaluate("n => n.closest('[role=status]') !== null")
    assert fanout_state(fan) == {"pressed": "false", "count": OFF_COUNT, "rows": 2,
                                 "take": ["The point: a join keeps every match."]}


@pytest.mark.parametrize("width", [1280, 400])
def test_fanout_values_do_not_break_mid_value(browser, base_url, width):
    """An ID or a date stays on one line, in the strips and in the table."""
    ctx = browser.new_context(viewport={"width": width, "height": 800})
    try:
        page = ctx.new_page()
        fan = open_fixture(page, base_url, "#fanout")
        assert "birth on 2025-04-05" in fan.locator(".um-fan-birth").inner_text()
        for part in (".um-fan-birth", ".um-fan-stay >> nth=0", ".um-fan-stay >> nth=1",
                     "tbody tr >> nth=0", "tbody tr >> nth=1"):
            held = fan.locator(part).locator(".um-nb").evaluate_all(
                "ns => ns.map(n => [n.textContent, getComputedStyle(n).whiteSpace, n.getClientRects().length])")
            values = [v for v, _, _ in held]
            want = ["2025-04-05"] if "birth" in part else ["2025-04-04"] if part.endswith("nth=0") else ["2025-03-10"]
            if part == ".um-fan-birth":
                want = ["MRN-H05-017724", "2025-04-05"]
            elif part.startswith("tbody"):
                want = ["MRN-H05-017724", "2025-04-05"] + want
            assert values == want, (part, values)
            for value, white_space, line_boxes in held:
                assert white_space == "nowrap" and line_boxes == 1, (part, value, white_space, line_boxes)
        # Still text only: nothing in a cell became markup other than the spans
        assert fan.locator("tbody td *:not(.um-nb)").count() == 0
        assert fan.locator("tbody tr").first.locator("td").first.text_content() == \
            "H05 · MRN-H05-017724 · birth on 2025-04-05"
        b = fan.bounding_box()
        assert b["x"] >= 0 and b["x"] + b["width"] <= width + 0.5, b
    finally:
        ctx.close()


def test_fanout_toggle(page, base_url):
    fan = open_fixture(page, base_url, "#fanout")
    btn = fan.locator(".um-fanout-toggle")
    btn.click()
    assert fanout_state(fan) == {"pressed": "true", "count": ON_COUNT, "rows": 1,
                                 "take": ["With delivery stays only: one row per birth."]}
    extra = fan.locator(".um-fan-stay.is-extra")
    assert "is-off" in extra.get_attribute("class")
    assert "Filtered out" in extra.inner_text()          # said in words, not only by fading
    assert fan.locator(".um-fan svg path:visible").count() == 1
    assert fan.locator("tbody tr").count() == 2          # hidden, not removed
    btn.click()
    assert fanout_state(fan)["pressed"] == "false"
    assert fanout_state(fan)["count"] == OFF_COUNT
    assert fanout_state(fan)["rows"] == 2
    assert "Filtered out" not in extra.inner_text()
    assert fan.locator(".um-fan svg path:visible").count() == 2


def test_fanout_keyboard(page, base_url):
    fan = open_fixture(page, base_url, "#fanout")
    btn = fan.locator(".um-fanout-toggle")
    btn.focus()
    page.keyboard.press("Enter")
    assert fanout_state(fan)["pressed"] == "true"
    assert fanout_state(fan)["count"] == ON_COUNT
    page.keyboard.press("Space")
    assert fanout_state(fan)["pressed"] == "false"
    assert fanout_state(fan)["count"] == OFF_COUNT
    assert btn.evaluate("n => n === document.activeElement")
    # Reachable by Tab from the page (not only by script focus)
    page.evaluate("document.activeElement.blur()")
    for _ in range(80):
        page.keyboard.press("Tab")
        if btn.evaluate("n => n === document.activeElement"):
            break
    else:
        raise AssertionError("Toggle not reachable by Tab")
    assert btn.evaluate("n => n.matches(':focus-visible')")
    assert btn.evaluate("n => getComputedStyle(n).outlineStyle") == "solid"


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("on", [False, True])
def test_fanout_contrast(browser, base_url, scheme, on):
    ctx = browser.new_context(color_scheme=scheme)
    try:
        page = ctx.new_page()
        fan = open_fixture(page, base_url, "#fanout")
        if on:
            fan.locator(".um-fanout-toggle").click()
        assert rgb(fan.evaluate("n => getComputedStyle(n).backgroundColor")) == NAVY
        sels = [".um-fanout-caption", ".um-fan-birth", ".um-fan-birth .um-fan-tag", ".um-fan-stay.is-extra",
                ".um-fan-stay.is-extra .um-fan-tag", "th", "tbody tr:first-child td", ".um-fanout-count",
                ".um-fanout-count b", ".um-take:visible", ".um-take:visible strong", ".um-fanout-toggle"]
        sels += [".um-fan-off-label"] if on else ["tbody tr.is-extra td"]
        for sel in sels:
            n = fan.locator(sel).first
            s = n.evaluate("""n => { let op = 1; for (let e = n; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity);
              return { color: getComputedStyle(n).color, op }; }""")
            assert s["op"] == 1, sel            # faded by color, so the measured contrast is real
            c = contrast(rgb(s["color"]), rgb(n.evaluate(BG_JS)))
            assert c >= 4.5, (sel, c)
        for p in fan.locator(".um-fan svg path:visible").all():
            assert contrast(rgb(p.evaluate("n => getComputedStyle(n).stroke")), NAVY) >= 3
    finally:
        ctx.close()


# ------------------------------------------------------ all three: motion ----
@pytest.mark.parametrize("sel", ["#flow", "#keycompare", "#fanout"])
def test_pictures_hold_still_with_reduced_motion(page, base_url, sel):
    page.emulate_media(reduced_motion="reduce")
    box = open_fixture(page, base_url, sel)
    box.scroll_into_view_if_needed()
    assert page.evaluate(MOVING_JS, sel) == 0
    if sel == "#fanout":
        box.locator(".um-fanout-toggle").click()
        assert page.evaluate(MOVING_JS, sel) == 0


@pytest.mark.parametrize("sel", ["#flow", "#keycompare", "#fanout"])
def test_pictures_no_sideways_scroll_at_400(browser, base_url, sel):
    ctx = browser.new_context(viewport={"width": 400, "height": 800})
    try:
        page = ctx.new_page()
        box = open_fixture(page, base_url, sel)
        b = box.bounding_box()
        assert b["x"] >= 0 and b["x"] + b["width"] <= 400.5, b
        assert box.evaluate("n => n.scrollWidth <= n.clientWidth + 1")
        if sel == "#fanout":                      # the lines hide; the strips stack
            assert box.locator(".um-fan svg").is_hidden()
    finally:
        ctx.close()


def test_pictures_are_not_presenter_stops(page, base_url):
    """Like the linkage strips and the viewer, a picture belongs to the section
    it sits in: N and P do not stop on it."""
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    page.wait_for_selector("#fanout.is-ready")
    for _ in range(12):
        page.keyboard.press("n")
        assert not page.evaluate("document.activeElement.matches('.um-flow, .um-keycompare, .um-fanout')")
