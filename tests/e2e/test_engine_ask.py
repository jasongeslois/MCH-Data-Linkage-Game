"""Dialogue questions: a dialogue can end with a three-choice question the
player clicks (fixture page, no network). Questions never touch levels,
badges, report boxes or the case board."""
import json
import re
from pathlib import Path

from progress_state import STORE_KEY

ROOT = Path(__file__).resolve().parents[2]
AXE = (ROOT / "tests" / "vendor" / "axe-core" / "axe.min.js").read_text()
FIXTURE = "/tests/fixtures/engine.html"
QUESTION = "Before we believe a drop that big, what would you check first?"
HINT_1 = ("Care rarely halves a rate in one year. Think about where the number came from: "
          "a script that joins two files.")
HINT_3 = "Fewer births would shrink both parts of the rate. Think about which part could fall on its own."
REPLY = ("Right. If fewer births found their hospital stay, fewer cases would show up, "
         "and the rate would fall on paper.")
CHOICES = "#dq button.um-ask-opt"
WRONG_1, RIGHT, WRONG_3 = 0, 1, 2

# Counts saves of the game's progress (not of Presenter view)
COUNT_SAVES = """window.umSaves = 0;
const realSet = Storage.prototype.setItem;
Storage.prototype.setItem = function (k, v) {
  if (k === '%s') window.umSaves++;
  return realSet.call(this, k, v);
};""" % STORE_KEY


def to_question(page, base_url):
    page.goto(base_url + FIXTURE)
    nxt = page.locator("#dq .um-dialogue-nav button")
    nxt.click()
    nxt.click()
    page.locator(CHOICES).first.wait_for()


def choice(page, n):
    return page.locator(CHOICES).nth(n)


def classes(loc):
    return loc.evaluate("b => Array.from(b.classList)")


def axe_violations(page):
    # Mid-fade text would read as low contrast: let the reveal finish first
    page.wait_for_function("document.getAnimations().every(a => a.playState !== 'running')")
    if not page.evaluate("typeof axe !== 'undefined'"):
        page.add_script_tag(content=AXE)
    res = page.evaluate("axe.run(document, { runOnly: { type: 'tag', values: "
                        "['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } })")
    return [(v["id"], [n["target"] for n in v["nodes"]]) for v in res["violations"]]


def test_ask_is_last_panel(page, base_url):
    page.goto(base_url + FIXTURE)
    assert page.locator("#dq .um-dialogue-count").inner_text() == "1/3"
    assert page.locator(CHOICES).count() == 0 or not page.locator(CHOICES).first.is_visible()
    nxt = page.locator("#dq .um-dialogue-nav button")
    nxt.click()
    assert page.locator("#dq .um-dialogue-count").inner_text() == "2/3"
    nxt.click()
    assert page.locator("#dq .um-dialogue-count").inner_text() == "3/3"
    group = page.locator("#dq").get_by_role("group", name=QUESTION)
    assert group.count() == 1
    assert group.evaluate("g => g.classList.contains('um-ask-choices')")
    assert group.locator("button.um-ask-opt").count() == 3
    assert page.locator(CHOICES).nth(0).is_visible()
    # The question joins the log as a line; no Next button on this panel
    assert page.locator("#dq .um-dialogue-text p").last.inner_text() == QUESTION
    assert page.locator("#dq .um-dialogue-live").text_content() == QUESTION
    assert not page.locator("#dq .um-dialogue-nav button").is_visible()


def test_ask_wrong_then_right(page, base_url):
    to_question(page, base_url)
    choice(page, WRONG_1).click()
    wrong = choice(page, WRONG_1)
    assert "is-wrong" in classes(wrong)
    assert wrong.is_disabled()
    assert wrong.evaluate("b => getComputedStyle(b).textDecorationLine") == "line-through"
    named = page.locator("#dq").get_by_role("button", name=re.compile(r"\(not this one\)$"))
    assert named.count() == 1
    assert named.evaluate("b => b === document.querySelectorAll('#dq button.um-ask-opt')[0]")
    hidden = wrong.locator(".visually-hidden")
    assert hidden.text_content() == " (not this one)"
    assert page.locator("#dq .um-portrait [data-sprite]").get_attribute("data-sprite") == "linda_skeptical"
    assert page.locator("#dq p.um-ask-hint").inner_text() == HINT_1
    assert page.evaluate("document.activeElement.matches('#dq button.um-ask-opt:not(:disabled)')")

    choice(page, RIGHT).click()
    right = choice(page, RIGHT)
    assert "is-right" in classes(right)
    assert right.inner_text().startswith("✓ ")
    assert all(choice(page, n).is_disabled() for n in range(3))
    assert page.locator("#dq .um-portrait [data-sprite]").get_attribute("data-sprite") == "linda_approving"
    assert page.locator("#dq p.um-ask-reply").inner_text() == REPLY
    assert page.locator("#dq .um-ask-hint").count() == 0
    done = page.locator("#dq .um-dialogue-nav button")
    assert done.is_visible() and done.inner_text() == "Done"
    assert page.evaluate("document.activeElement === document.querySelector('#dq .um-dialogue-nav button')")
    # Done behaves as before: the dialogue is done and keeps focus
    done.click()
    assert page.locator("#dq").evaluate("b => b.classList.contains('is-done')")
    assert not done.is_visible()
    assert page.evaluate("document.activeElement === document.getElementById('dq')")


def test_ask_two_misses_leave_one(page, base_url):
    to_question(page, base_url)
    choice(page, WRONG_1).click()
    choice(page, WRONG_3).click()
    assert page.locator(CHOICES + ":not(:disabled)").count() == 1
    assert page.locator("#dq p.um-ask-hint").count() == 1
    assert page.locator("#dq p.um-ask-hint").inner_text() == HINT_3
    assert page.evaluate("document.activeElement === document.querySelectorAll('#dq button.um-ask-opt')[1]")
    # Keyboard: Enter on the last choice answers
    page.keyboard.press("Enter")
    assert "is-right" in classes(choice(page, RIGHT))


def test_ask_announces(page, base_url):
    to_question(page, base_url)
    live = page.locator("#dq .um-dialogue-live")
    assert live.get_attribute("aria-live") == "polite"
    choice(page, WRONG_1).click()
    assert live.text_content() == HINT_1
    choice(page, RIGHT).click()
    assert live.text_content() == REPLY


def test_ask_persists_and_resets(page, base_url):
    to_question(page, base_url)
    choice(page, WRONG_1).click()
    choice(page, RIGHT).click()
    stored = json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))
    assert stored["asked"] == {"l1-check-first": True}
    page.reload()
    dq = page.locator("#dq")
    assert dq.evaluate("b => b.classList.contains('is-done')")
    assert choice(page, RIGHT).is_visible()
    assert "is-right" in classes(choice(page, RIGHT))
    assert page.locator(CHOICES + ".is-wrong").count() == 0
    assert all(choice(page, n).is_disabled() for n in range(3))
    assert page.locator("#dq p.um-ask-reply").inner_text() == REPLY
    assert page.locator("#dq .um-ask-hint").count() == 0
    assert page.locator("#dq .um-portrait [data-sprite]").get_attribute("data-sprite") == "linda_approving"
    assert not page.locator("#dq .um-dialogue-nav button").is_visible()
    page.on("dialog", lambda d: d.accept())
    with page.expect_navigation():
        page.locator(".um-hud button", has_text="Reset").click()
    assert page.locator("#dq .um-dialogue-count").inner_text() == "1/3"
    assert page.locator("#dq").evaluate("b => !b.classList.contains('is-done')")
    stored = json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))
    assert stored == {"levels": {}, "bonus": {}, "asked": {}}


def test_ask_repeat_clicks(page, base_url):
    page.add_init_script(COUNT_SAVES)
    to_question(page, base_url)
    wrong = choice(page, WRONG_1)
    wrong.dblclick()
    wrong.click(force=True)
    assert page.locator("#dq .um-ask-hint").count() == 1
    assert page.locator(CHOICES + ".is-wrong").count() == 1
    # A disabled choice can't take focus, and keys or clicks sent straight to
    # it change nothing
    before = page.locator("#dq").evaluate("b => b.innerHTML")
    wrong.evaluate("b => b.focus()")
    assert not wrong.evaluate("b => b === document.activeElement")
    wrong.evaluate("""b => {
      for (const type of ['keydown', 'keypress', 'keyup'])
        b.dispatchEvent(new KeyboardEvent(type, { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true }));
      b.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      b.click();
    }""")
    assert page.locator("#dq").evaluate("b => b.innerHTML") == before
    assert page.locator(CHOICES + ".is-right").count() == 0
    assert page.locator("#dq p.um-ask-hint").inner_text() == HINT_1
    assert page.evaluate("window.umSaves") == 0
    # Tries in the report box are untouched: one wrong report is still the
    # first try, so the where-to-look help (after two) stays hidden.
    page.fill("#um-report-1", "5")
    page.locator("#um-report-1").press("Enter")
    page.wait_for_function("document.querySelector('.um-feedback').textContent !== ''")
    assert page.locator(".um-report .um-where").is_hidden()
    assert page.evaluate("UM_GAME.getProgress()") == []

    right = choice(page, RIGHT)
    right.dblclick()
    right.click(force=True)
    assert page.evaluate("window.umSaves") == 1
    assert page.locator("#dq .um-ask-reply").count() == 1
    stored = json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))
    assert stored["levels"] == {}
    assert stored["asked"] == {"l1-check-first": True}


def test_ask_storage_blocked(page, base_url):
    page.add_init_script("Storage.prototype.setItem = function () { throw new Error('blocked'); };")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    to_question(page, base_url)
    choice(page, WRONG_3).click()
    choice(page, RIGHT).click()
    assert "is-right" in classes(choice(page, RIGHT))
    assert page.locator("#dq p.um-ask-reply").inner_text() == REPLY
    done = page.locator("#dq .um-dialogue-nav button")
    assert done.is_visible() and done.inner_text() == "Done"
    assert errors == []


def test_ask_no_effect_on_progress(page, base_url):
    to_question(page, base_url)
    choice(page, WRONG_1).click()
    choice(page, RIGHT).click()
    assert page.evaluate("UM_GAME.getProgress()") == []
    assert page.evaluate("UM_GAME.getSkipped()") == []
    assert "Badges 0" in page.locator(".um-hud").inner_text()
    assert page.locator("#board .um-card.is-open, #board .um-card.is-skipped").count() == 0
    assert page.locator("dialog.um-badge-dialog").count() == 0
    assert page.locator(".um-report").evaluate("b => !b.classList.contains('is-solved') && !b.classList.contains('is-skipped')")


def test_ask_presenter_keys(page, base_url):
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    to_question(page, base_url)
    assert page.evaluate("document.documentElement.classList.contains('um-presenter')")
    choice(page, WRONG_1).focus()
    page.keyboard.press("n")
    assert page.evaluate("document.activeElement.matches('.um-hud, h2, .um-sofar, .um-dialogue, .um-report, .um-board')")
    assert page.locator(CHOICES + ".is-wrong, " + CHOICES + ".is-right").count() == 0
    choice(page, RIGHT).focus()
    page.keyboard.press("p")
    assert page.evaluate("document.activeElement.matches('.um-hud, h2, .um-sofar, .um-dialogue, .um-report, .um-board')")
    assert page.locator(CHOICES + ".is-wrong, " + CHOICES + ".is-right").count() == 0


def test_ask_malformed_falls_back(page, base_url):
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page.goto(base_url + FIXTURE)
    bad = page.locator("#dq-bad")
    assert bad.locator(".um-ask-opt").count() == 0
    assert bad.locator(".um-dialogue-count").inner_text() == "1/1"
    assert bad.locator(".um-dialogue-nav button").inner_text() == "Done"
    assert not bad.get_by_text("A question with two options?").is_visible()
    assert any("bad-two-options" in w for w in warnings), warnings


def test_old_save_has_no_asked(page, base_url):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    # A save from before questions and bonus badges: one skipped level only
    old = {"levels": {"1": {"skipped": True, "at": "2026-11-01T10:00:00.000Z"}}}
    page.add_init_script(f"if (!sessionStorage.getItem('seeded')) {{ sessionStorage.setItem('seeded', '1'); "
                         f"localStorage.setItem('{STORE_KEY}', {json.dumps(json.dumps(old))}); }}")
    to_question(page, base_url)
    assert page.evaluate("UM_GAME.getSkipped()") == [1]
    assert page.evaluate("UM_GAME.getProgress()") == []
    choice(page, RIGHT).click()
    assert "is-right" in classes(choice(page, RIGHT))
    stored = json.loads(page.evaluate(f"localStorage.getItem('{STORE_KEY}')"))
    assert stored["asked"] == {"l1-check-first": True}
    assert stored["levels"] == old["levels"]          # the skip survives the new save
    page.reload()
    assert "is-right" in classes(choice(page, RIGHT))
    assert page.evaluate("UM_GAME.getSkipped()") == [1]
    assert errors == []


def test_ask_missing_reply_or_hint_warns(page, base_url):
    """A right answer with no data-reply, or a wrong one with no data-hint, is
    an authoring slip: warn in the console, but the question still works."""
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
      const opts = document.querySelectorAll('#dq .um-opt');
      opts[1].removeAttribute('data-reply');
      opts[0].removeAttribute('data-hint');
    });""")
    to_question(page, base_url)
    ours = [w for w in warnings if "l1-check-first" in w]
    assert any("data-reply" in w for w in ours), warnings
    assert any("data-hint" in w for w in ours), warnings
    choice(page, WRONG_1).click()
    assert "is-wrong" in classes(choice(page, WRONG_1))
    choice(page, RIGHT).click()
    assert "is-right" in classes(choice(page, RIGHT))
    assert page.locator("#dq .um-dialogue-nav button").inner_text() == "Done"
    # The well-formed question warns about nothing
    page.evaluate(f"localStorage.removeItem('{STORE_KEY}')")
    warnings.clear()
    page2 = page.context.new_page()
    page2.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page2.goto(base_url + FIXTURE)
    page2.locator("#dq.is-ready").wait_for()
    assert not any("l1-check-first" in w for w in warnings), warnings


def test_ask_axe_and_motion(page, base_url):
    to_question(page, base_url)
    assert choice(page, RIGHT).evaluate("b => getComputedStyle(b).animationName") != "none"
    assert axe_violations(page) == []                 # asked
    choice(page, WRONG_1).click()
    assert axe_violations(page) == []                 # missed
    choice(page, RIGHT).click()
    assert axe_violations(page) == []                 # answered
    # Reduced motion: no animation on the choices or the reply
    page.emulate_media(reduced_motion="reduce")
    page.evaluate(f"localStorage.removeItem('{STORE_KEY}')")
    to_question(page, base_url)
    for n in range(3):
        assert choice(page, n).evaluate("b => getComputedStyle(b).animationName") == "none"
    choice(page, WRONG_1).click()
    choice(page, RIGHT).click()
    for sel in ("#dq .um-ask-opt", "#dq .um-ask-hint, #dq .um-ask-reply"):
        for name in page.locator(sel).evaluate_all("ns => ns.map(n => getComputedStyle(n).animationName)"):
            assert name == "none"


def test_ask_hint_scrolls_into_view_at_720p(page, base_url):
    """At 1280x720 in Presenter view, when a wrong pick inserts a hint past
    the bottom of the window, the hint scrolls into view and focus stays on
    the next open choice."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.emulate_media(reduced_motion="reduce")
    page.add_init_script("try { localStorage.setItem('um:presenter', '1'); } catch (e) {}")
    page.goto(base_url + FIXTURE)
    # Give the page room below #dq and position #dq so the choices fit near
    # the bottom edge, pushing the inserted hint below y = 720 before scroll.
    page.evaluate("document.body.style.paddingBottom = '100vh'")
    nxt = page.locator("#dq .um-dialogue-nav button")
    nxt.click()
    nxt.click()
    page.locator(CHOICES).first.wait_for()
    page.evaluate("""() => {
      const last = document.querySelectorAll('#dq button.um-ask-opt')[2];
      const r = last.getBoundingClientRect();
      window.scrollTo({ top: window.scrollY + r.bottom - (window.innerHeight - 6), behavior: 'instant' });
    }""")
    choice(page, WRONG_1).click()
    hint = page.locator("#dq p.um-ask-hint")
    r = hint.bounding_box()
    assert r["y"] >= 0 and r["y"] + r["height"] <= 720, r
    assert page.evaluate("document.activeElement.matches('#dq button.um-ask-opt:not(:disabled)')")
