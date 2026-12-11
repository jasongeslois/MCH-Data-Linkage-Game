"""Engine pieces for Levels 2-5: answer fill anywhere, the map, the bonus
badge and next links (fixture page, no network). Level 2 in the fixture uses
the test IDs H01,H03, not the real answer."""
FIXTURE = "/tests/fixtures/engine.html"
LEVEL2 = FIXTURE + "?level2"


def solve(page, level, value):
    page.fill(f"#um-report-{level}", value)
    page.locator(f"#um-report-{level}").press("Enter")
    page.locator("dialog.um-badge-dialog button").click()


def test_answer_fill_anywhere(page, base_url):
    page.goto(base_url + FIXTURE)
    fill = page.locator("#fill-anywhere .um-answer")
    assert fill.inner_text() == "?"
    solve(page, 1, "42")
    assert fill.inner_text() == "42"
    # Still filled after a reload, and the dialogue fill still works
    page.reload()
    assert fill.inner_text() == "42"
    assert page.locator("#d3 .um-answer").inner_text() == "42"


def _mark_centers(page):
    return page.evaluate("""() => {
      const art = document.querySelector('#map .um-map-art svg').getBoundingClientRect();
      const [w, h] = document.querySelector('#map .um-map-art svg').getAttribute('viewBox')
        .split(' ').slice(2).map(Number);
      const marks = Array.from(document.querySelectorAll('#map .um-map-mark')).map(m => {
        const r = m.getBoundingClientRect();
        return {id: m.dataset.site, x: r.left + r.width / 2, y: r.top + r.height / 2};
      });
      return {left: art.left, top: art.top, sx: art.width / w, sy: art.height / h, marks};
    }""")


def test_map_marks_only_after_solve(page, base_url):
    page.goto(base_url + LEVEL2)
    assert page.locator("#map .um-map-art svg[role=img]").count() == 1
    assert page.locator("#map .um-map-mark").count() == 0
    assert "2025 linkage" not in page.locator("#map table").inner_text()
    assert page.locator("#map .um-map-note").count() == 0
    solve(page, 2, "h03, h01")
    page.wait_for_timeout(500)          # let the fade-in finish
    marks = page.locator("#map .um-map-mark")
    assert marks.count() == 2
    for i in range(2):
        assert marks.nth(i).get_attribute("aria-hidden") == "true"
        assert "✗" in marks.nth(i).text_content()
    sites = page.evaluate("window.UM_MAP_SITES")
    geo = _mark_centers(page)
    assert sorted(m["id"] for m in geo["marks"]) == ["H01", "H03"]
    for m in geo["marks"]:
        x, y = sites[m["id"]]
        want_x = geo["left"] + (x + 0.5) * geo["sx"]
        want_y = geo["top"] + (y + 0.5) * geo["sy"]
        assert abs(m["x"] - want_x) <= 2 and abs(m["y"] - want_y) <= 2, (m, want_x, want_y)
    table = page.locator("#map table")
    heads = table.locator("thead th")
    assert heads.nth(1).inner_text() == "2025 linkage"          # right after ID
    assert table.locator("tbody tr").first.locator("td").nth(1).evaluate("n => n.classList.contains('um-map-status')")
    rows = {r.locator("td").first.inner_text(): r.locator("td.um-map-status").inner_text()
            for r in table.locator("tbody tr").all()}
    assert rows["H01"] == "✗ Broken" and rows["H03"] == "✗ Broken"
    assert rows["H02"] == "✓ Linking"
    # The birth center has no hospital stay to link
    assert rows["BC1"] == "— Not linked (no hospital stay)"
    note = page.locator("#map .um-map-note")
    assert note.count() == 1 and "new AHDS platform" in note.inner_text()
    # Same marks after a reload (from saved progress), no duplicate column
    page.reload()
    assert page.locator("#map .um-map-mark").count() == 2
    assert page.locator("#map thead th", has_text="2025 linkage").count() == 1
    assert page.locator("#map .um-map-note").count() == 1


def test_map_table_visible(page, base_url):
    page.goto(base_url + FIXTURE)
    table = page.locator("#map table")
    assert table.is_visible()
    assert table.evaluate("t => !t.closest('.visually-hidden, [aria-hidden=true]')")
    assert table.locator("caption").inner_text() == "Atlantis hospitals and birth center"
    alt = page.evaluate("window.UM_ART_ALT.map_atlantis")
    assert alt and page.locator("#map .um-map-art svg").get_attribute("aria-label") == alt


def test_bonus_awarded_once(page, base_url):
    page.goto(base_url + FIXTURE)
    page.evaluate("UM_GAME.awardBonus('Plot Twist', 'You plotted the drop.')")
    dlg = page.locator("dialog.um-badge-dialog")
    assert dlg.count() == 1
    assert "Plot Twist" in dlg.inner_text()
    dlg.locator("button").click()
    page.evaluate("UM_GAME.awardBonus('Plot Twist', 'You plotted the drop.')")
    page.wait_for_timeout(200)
    assert page.locator("dialog.um-badge-dialog").count() == 0
    assert "Badges 1" in page.locator(".um-hud").inner_text()
    import json
    stored = json.loads(page.evaluate("localStorage.getItem('um:the-unmatched:v1')"))
    assert stored["bonus"]["plot_twist"]["badge"] == "Plot Twist"
    page.reload()
    assert "Badges 1" in page.locator(".um-hud").inner_text()
    page.evaluate("UM_GAME.awardBonus('Plot Twist', 'again')")
    page.wait_for_timeout(200)
    assert page.locator("dialog.um-badge-dialog").count() == 0


def test_bonus_old_save_without_bonus_field(page, base_url):
    page.add_init_script("""try { if (!sessionStorage.getItem('seeded')) {
      sessionStorage.setItem('seeded', '1');
      localStorage.setItem('um:the-unmatched:v1', JSON.stringify({levels: {"1": {solved: true,
        answer: "42", evidence: "x", badge: "Join Inspector"}}})); } } catch (e) {}""")
    page.goto(base_url + FIXTURE)
    assert "Badges 1" in page.locator(".um-hud").inner_text()
    page.evaluate("UM_GAME.awardBonus('Plot Twist', 'e')")
    page.locator("dialog.um-badge-dialog button").click()
    assert "Badges 2" in page.locator(".um-hud").inner_text()


def test_bonus_exercise_feedback_awards_badge(page, base_url):
    page.goto(base_url + FIXTURE)
    # A wrong grade does nothing
    page.evaluate("""() => { const a = document.createElement('div');
      a.className = 'alert exercise-grade alert-danger';
      document.getElementById('bonus-out').appendChild(a); }""")
    page.wait_for_timeout(200)
    assert page.locator("dialog.um-badge-dialog").count() == 0
    # quarto-live's correct state: .alert.exercise-grade.alert-success
    page.evaluate("""() => { const a = document.createElement('div');
      a.className = 'alert exercise-grade alert-success';
      document.getElementById('bonus-out').appendChild(a); }""")
    page.locator("dialog.um-badge-dialog").wait_for()
    assert "Plot Twist" in page.locator("dialog.um-badge-dialog").inner_text()


def test_next_link(page, base_url):
    page.goto(base_url + FIXTURE)
    a = page.locator("#next a")
    assert a.count() == 1
    assert a.get_attribute("href") == "level-3.html"
    assert "Next: Level 3, Inspect the Keys" in a.inner_text()


def test_map_reduced_motion(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + LEVEL2)
    solve(page, 2, "H01,H03")
    mark = page.locator("#map .um-map-mark").first
    assert mark.evaluate("n => getComputedStyle(n).animationName") == "none"


def _all_sites_page(page, base_url, width):
    """The fixture with a test-only Level 2 state that marks every site (not the answer)."""
    import json
    state = {"levels": {"2": {"solved": True, "answer": "H01,H02,H03,H04,H05,H06,H07,H08,H09,BC1",
                              "evidence": "test", "badge": "Leftover Hunter"}}}
    page.add_init_script(f"localStorage.setItem('um:the-unmatched:v1', {json.dumps(json.dumps(state))});")
    page.goto(base_url + FIXTURE)
    page.add_style_tag(content=".um-map-art { width: %dpx !important; }" % width)
    page.wait_for_timeout(400)
    return page.evaluate("""() => Array.from(document.querySelectorAll('#map .um-map-mark')).map(m => {
      const r = m.getBoundingClientRect();
      return {id: m.dataset.site, x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width}; })""")


def test_map_rings_scale_and_never_overlap(page, base_url):
    import itertools
    for width, ring in ((768, 45), (400, 400 * 15 / 256), (240, 16)):
        marks = _all_sites_page(page, base_url, width)
        assert len(marks) == 10
        for m in marks:
            assert abs(m["w"] - ring) < 0.5, (width, m)
        for a, b in itertools.combinations(marks, 2):
            d = ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5
            # ring plus its 2 px outline on each side
            assert d >= (a["w"] + b["w"]) / 2 + 4, (width, a["id"], b["id"], d)
