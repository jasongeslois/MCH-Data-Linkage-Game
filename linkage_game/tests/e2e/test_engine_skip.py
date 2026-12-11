"""Report box: where-to-look help after two wrong tries, Skip after three, and
the skipped level state (fixture page, no network). The fixture's Level 1
answer is a test-only hash; Level 2 is skipped only by injection."""
import json
from pathlib import Path

import pytest

from progress_state import STORE_KEY, inject

ROOT = Path(__file__).resolve().parents[2]
AXE = (ROOT / "tests" / "vendor" / "axe-core" / "axe.min.js").read_text()
FIXTURE = "/tests/fixtures/engine.html"
WRONG = ("5", "6", "8", "9")


def submit(page, value):
    """Submit one answer and wait for the box to respond."""
    page.evaluate("document.querySelector('#um-report-1').closest('.um-report').querySelector('.um-feedback').textContent = ''")
    page.fill("#um-report-1", value)
    page.locator("#um-report-1").press("Enter")
    page.wait_for_function("document.querySelector('.um-feedback').textContent !== ''")


def wrong_tries(page, n):
    for value in WRONG[:n]:
        submit(page, value)


def skip(page):
    wrong_tries(page, 3)
    page.locator(".um-skip").click()


def test_where_after_two_wrong(page, base_url):
    page.goto(base_url + FIXTURE)
    where = page.locator(".um-report .um-where")
    assert where.count() == 1
    assert where.is_hidden()
    wrong_tries(page, 1)
    assert where.is_hidden()
    submit(page, WRONG[1])
    assert where.is_visible()
    assert where.inner_text().startswith("Where to look:")
    # Announced through the feedback live region, once
    assert "Run the Solution in Step 2." in page.locator(".um-feedback").text_content()
    submit(page, WRONG[2])
    assert "Run the Solution in Step 2." not in page.locator(".um-feedback").text_content()


def test_skip_after_three_wrong(page, base_url):
    page.goto(base_url + FIXTURE)
    assert page.locator(".um-skip").count() == 0
    wrong_tries(page, 2)
    assert page.locator(".um-skip").count() == 0
    # An empty submit doesn't count as a try
    page.fill("#um-report-1", "")
    page.locator("#um-report-1").press("Enter")
    page.locator(".um-feedback", has_text="Type your answer first.").wait_for()
    assert page.locator(".um-skip").count() == 0
    submit(page, WRONG[2])
    skip_btn = page.locator("button.um-btn.um-btn-ghost.um-skip")
    assert skip_btn.count() == 1
    assert skip_btn.inner_text() == "Skip and continue"


def test_skip_marks_level(page, base_url):
    page.goto(base_url + FIXTURE)
    assert page.locator("#scene").is_hidden()
    skip(page)
    assert page.locator(".um-report").evaluate("b => b.classList.contains('is-skipped')")
    assert page.locator("#scene").is_visible()
    assert page.locator("#um-report-1").is_enabled()
    assert page.locator(".um-report button[type=submit]").is_enabled()
    assert page.locator(".um-skip").count() == 0
    assert page.locator(".um-feedback").inner_text() == \
        "Skipped. You can still report the answer here to earn the badge."
    assert page.evaluate("UM_GAME.getSkipped()") == [1]
    assert page.evaluate("UM_GAME.getProgress()") == []
    hud = page.locator(".um-hud")
    assert "Badges 0" in hud.inner_text()
    pip = hud.locator(".um-pip").first
    assert pip.evaluate("p => p.classList.contains('is-skipped') && !p.classList.contains('is-on')")
    assert hud.locator(".visually-hidden").first.text_content() == "Evidence: 0 of 5 found, 1 skipped"
    assert page.locator("dialog.um-badge-dialog").count() == 0
    stored = json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))
    assert set(stored["levels"]["1"]) == {"skipped", "at"}
    assert page.locator("#levels .um-level-skipped").text_content() == " (skipped)"
    assert page.locator("#levels a").first.inner_text().endswith(" (skipped)")


def test_skip_reveals_no_answer(page, base_url):
    inject(page, [], skipped=[2])
    page.goto(base_url + FIXTURE)
    skip(page)
    assert page.locator("#scene .um-answer").inner_text() == "(skipped)"
    assert page.locator("#fill-anywhere .um-answer").inner_text() == "(skipped)"
    assert page.locator("#map .um-map-mark").count() == 0
    assert page.locator("#map .um-map-status").count() == 0
    card = page.locator("#board .um-card").nth(1)
    assert card.evaluate("c => c.classList.contains('is-skipped')")
    assert card.locator(".um-card-body").inner_text() == "Skipped"
    assert page.locator("#board .um-note.is-struck").count() == 0
    assert "42" not in page.locator("#scene").inner_text()


def test_solve_after_skip(page, base_url):
    page.goto(base_url + FIXTURE)
    skip(page)
    page.fill("#um-report-1", "42")
    page.locator("#um-report-1").press("Enter")
    page.locator("dialog.um-badge-dialog").wait_for()
    assert page.evaluate("UM_GAME.getSkipped()") == []
    assert page.evaluate("UM_GAME.getProgress()") == [1]
    page.locator("dialog.um-badge-dialog button").click()
    pip = page.locator(".um-hud .um-pip").first
    assert pip.evaluate("p => p.classList.contains('is-on') && !p.classList.contains('is-skipped')")
    assert page.locator("#scene .um-answer").inner_text() == "42"
    assert page.locator(".um-level-skipped").count() == 0
    assert page.locator(".um-report").evaluate("b => b.classList.contains('is-solved') && !b.classList.contains('is-skipped')")


def test_skipped_persists_and_resets(page, base_url):
    page.goto(base_url + FIXTURE)
    skip(page)
    page.reload()
    assert page.locator(".um-report").evaluate("b => b.classList.contains('is-skipped')")
    assert page.locator("#scene").is_visible()
    assert page.locator(".um-skip").count() == 0
    assert page.locator("#um-report-1").is_enabled()
    assert page.evaluate("UM_GAME.getSkipped()") == [1]
    page.on("dialog", lambda d: d.accept())
    with page.expect_navigation():
        page.locator(".um-hud button", has_text="Reset").click()
    assert page.evaluate("UM_GAME.getSkipped()") == []
    assert page.locator(".um-report").evaluate("b => !b.classList.contains('is-skipped')")
    assert page.locator("#scene").is_hidden()


def test_ending_lists_skipped(page, base_url):
    inject(page, [1, 3, 4, 5], skipped=[2])
    page.goto(base_url + FIXTURE)
    status = page.locator(".um-ending-status")
    assert "You've solved 4." in status.inner_text()
    links = status.locator("ul.um-ending-skipped li a")
    assert links.count() == 1
    assert links.inner_text() == "Level 2: Who Didn't Match? (skipped)"
    assert links.get_attribute("href").endswith("levels/level-2.html#um-report-2")
    assert page.locator("#closed").is_hidden()


def test_ending_closed_when_all_solved(page, base_url):
    inject(page, [1, 2, 3, 4, 5])
    page.goto(base_url + FIXTURE)
    assert page.locator("#closed").is_visible()
    assert page.locator(".um-ending-status").is_hidden()


def test_ending_closed_hidden_with_four_solved_no_skips(page, base_url):
    inject(page, [1, 2, 3, 4])
    page.goto(base_url + FIXTURE)
    assert page.locator("#closed").is_hidden()
    assert page.locator(".um-ending-status").is_visible()
    assert page.locator("ul.um-ending-skipped").count() == 0


def test_where_note_shown_on_load_when_skipped(page, base_url):
    inject(page, [], skipped=[1])
    page.goto(base_url + FIXTURE)
    where = page.locator(".um-report .um-where")
    assert where.is_visible()
    assert where.inner_text().startswith("Where to look:")
    # Shown at once, not announced: the live region stays as the skipped note
    assert page.locator(".um-feedback").inner_text() == \
        "Skipped. You can still report the answer here to earn the badge."


def test_stray_saved_level_keys_are_not_skipped_levels(page, base_url):
    page.add_init_script(f"localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps({'levels': {'7': {'skipped': True}, '0': {'skipped': True}, '1.5': {'skipped': True}, '2': {'skipped': True}}, 'bonus': {}}))});")
    page.goto(base_url + FIXTURE)
    assert page.evaluate("UM_GAME.getSkipped()") == [2]
    assert page.locator(".um-hud .visually-hidden").first.text_content() == "Evidence: 0 of 5 found, 1 skipped"
    links = page.locator(".um-ending-status ul.um-ending-skipped li a")
    assert links.count() == 1


def test_ending_link_uses_quarto_offset(page, base_url):
    inject(page, [], skipped=[2])
    page.add_init_script("""document.addEventListener('readystatechange', () => {
      if (document.readyState !== 'interactive' || document.querySelector('meta[name="quarto:offset"]')) return;
      const m = document.createElement('meta'); m.name = 'quarto:offset'; m.content = '../';
      document.head.appendChild(m); });""")
    page.goto(base_url + FIXTURE)
    link = page.locator("ul.um-ending-skipped a")
    assert link.get_attribute("href") == "../levels/level-2.html#um-report-2"


def test_old_save_loads(page, base_url):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    old = {"levels": {"1": {"solved": True, "answer": "42", "evidence": "x", "badge": "Join Inspector"}}}
    page.add_init_script(f"localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(old))});")
    page.goto(base_url + FIXTURE)
    assert page.locator(".um-hud .um-pip").first.evaluate("p => p.classList.contains('is-on')")
    assert page.evaluate("UM_GAME.getSkipped()") == []
    assert errors == []


def test_skip_keyboard_and_axe(page, base_url):
    page.goto(base_url + FIXTURE)
    wrong_tries(page, 3)
    for _ in range(5):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.classList.contains('um-skip')"):
            break
    assert page.evaluate("document.activeElement.classList.contains('um-skip')")
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement === document.getElementById('scene')")
    page.add_script_tag(content=AXE)
    res = page.evaluate("axe.run(document, { runOnly: { type: 'tag', values: "
                        "['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } })")
    assert [(v["id"], [n["target"] for n in v["nodes"]]) for v in res["violations"]] == []


IN_VIEW_JS = """sel => { const r = document.querySelector(sel).getBoundingClientRect();
  return r.top >= 0 && r.bottom <= window.innerHeight; }"""


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_report_hash_lands_on_box(page, base_url, motion):
    """A cold load of #um-report-N (the ending's skipped link) lands on the
    report box: its head and question label show, and the input has focus.
    The id is made by the engine, so the browser alone can't scroll to it."""
    page.emulate_media(reduced_motion=motion)
    page.set_viewport_size({"width": 1280, "height": 400})
    page.goto(base_url + FIXTURE + "#um-report-1")
    if motion == "reduce":       # instant: in place as soon as the page has loaded
        assert page.evaluate(IN_VIEW_JS, ".um-report-head")
    page.wait_for_function(IN_VIEW_JS, arg=".um-report-head", timeout=3000)
    page.wait_for_timeout(300)
    assert page.evaluate(IN_VIEW_JS, ".um-report-head")
    assert page.evaluate(IN_VIEW_JS, ".um-report-label")
    assert page.evaluate("document.activeElement === document.querySelector('#um-report-1')")


def test_no_hash_no_jump(page, base_url):
    page.set_viewport_size({"width": 1280, "height": 400})
    page.goto(base_url + FIXTURE + "#h-b-missing")
    page.wait_for_timeout(300)
    assert page.evaluate("window.scrollY") == 0
    assert page.evaluate("document.activeElement === document.body")
