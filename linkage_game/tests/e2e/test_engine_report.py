import json

FIXTURE = "/tests/fixtures/engine.html"


def submit(page, value):
    page.fill("#um-report-1", value)
    page.click("button:has-text('Report')")


def test_mood_switch(page, base_url):
    page.goto(base_url + FIXTURE)
    portrait = page.locator("#d1 .um-portrait [role=img]")
    assert "Dr. Linda Jackson" in portrait.get_attribute("aria-label")
    assert "skeptical" in portrait.get_attribute("aria-label")
    assert portrait.get_attribute("data-sprite") == "linda_skeptical"
    page.click("#d1 button:has-text('Next')")
    portrait = page.locator("#d1 .um-portrait [role=img]")
    assert portrait.get_attribute("data-sprite") == "linda_approving"
    assert "approval" in portrait.get_attribute("aria-label")


def test_unknown_speaker_has_no_portrait(page, base_url):
    page.goto(base_url + FIXTURE)
    assert page.locator("#d2 .um-portrait").count() == 0


def test_report_correct_formats(page, base_url):
    page.goto(base_url + FIXTURE)
    submit(page, "42.0")
    btn = page.locator("dialog.um-badge-dialog button")
    btn.wait_for()
    assert btn.evaluate("b => document.activeElement === b")


def test_report_wrong_tailored(page, base_url):
    page.goto(base_url + FIXTURE)
    submit(page, "7")
    status = page.locator("[role=status]", has_text="Tailored.")
    status.wait_for()


def test_progress_persists(page, base_url):
    page.goto(base_url + FIXTURE)
    submit(page, "42")
    page.locator("dialog.um-badge-dialog button").click()
    page.reload()
    assert page.locator(".um-report.is-solved").count() == 1
    stored = json.loads(page.evaluate("localStorage.getItem('um:the-unmatched:v1')"))
    assert stored["levels"]["1"]["answer"] == "42"
    assert page.locator("#scene").is_visible()


def test_storage_blocked(context, base_url):
    context.add_init_script(
        "Storage.prototype.getItem = function(){ throw new Error('blocked'); };"
        "Storage.prototype.setItem = function(){ throw new Error('blocked'); };"
    )
    page = context.new_page()
    page.set_default_timeout(4000)
    page.goto(base_url + FIXTURE)
    submit(page, "42")
    page.locator("dialog.um-badge-dialog").wait_for()
    assert page.locator(".um-report.is-solved").count() == 1
    assert "won't be saved" in page.locator(".um-hud").inner_text()


COUNTER = "window.__solved = []; document.addEventListener('um:solved', e => window.__solved.push(e.detail));"


def test_double_submit_single_dialog_and_event(context, base_url):
    context.add_init_script(COUNTER)
    page = context.new_page()
    page.set_default_timeout(4000)
    page.goto(base_url + FIXTURE)
    page.fill("#um-report-1", "42")
    page.evaluate("const f = document.querySelector('.um-report-form'); f.requestSubmit(); f.requestSubmit();")
    page.locator("dialog.um-badge-dialog").wait_for()
    page.wait_for_timeout(300)
    assert page.locator("dialog").count() == 1
    assert len(page.evaluate("window.__solved")) == 1


def test_double_wrong_counts_one_try(page, base_url):
    page.goto(base_url + FIXTURE)
    page.fill("#um-report-1", "5")
    page.evaluate("const f = document.querySelector('.um-report-form'); f.requestSubmit(); f.requestSubmit();")
    page.wait_for_timeout(300)
    assert "Please check" in page.locator(".um-feedback").inner_text()


def test_missing_answers_spec(page, base_url):
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base_url + FIXTURE)
    page.evaluate("delete window.UM_ANSWERS")
    submit(page, "42")
    page.locator(".um-feedback", has_text="This answer box isn't set up yet.").wait_for()
    assert errors == []


def test_normalized_answer_stored_and_shown(context, base_url):
    context.add_init_script(COUNTER)
    page = context.new_page()
    page.set_default_timeout(4000)
    page.goto(base_url + FIXTURE)
    submit(page, "42.0")
    page.locator("dialog.um-badge-dialog").wait_for()
    stored = json.loads(page.evaluate("localStorage.getItem('um:the-unmatched:v1')"))
    lv = stored["levels"]["1"]
    assert lv["answer"] == "42"
    assert lv["evidence"] == "Answer was 42%"
    assert page.evaluate("window.__solved") == [{"level": 1, "answer": "42"}]
    assert page.locator("#d3 .um-answer").inner_text() == "42"
    assert "Answer was 42%" in page.locator("dialog.um-badge-dialog").inner_text()


def test_missing_sprite_placeholder_labeled(page, base_url):
    # Serve an empty sprite sheet so the portrait falls back to a placeholder
    page.route("**/game/sprites.js", lambda r: r.fulfill(
        body="window.UM_SPRITES = {};", content_type="application/javascript"))
    page.goto(base_url + FIXTURE)
    ph = page.locator("#d1 .um-portrait .um-sprite-missing")
    assert ph.get_attribute("role") == "img"
    assert "Dr. Linda Jackson" in ph.get_attribute("aria-label")


def test_focus_not_lost_after_dialog_closes(page, base_url):
    page.goto(base_url + FIXTURE)
    submit(page, "42")
    page.locator("dialog.um-badge-dialog button").click()
    page.wait_for_timeout(200)
    assert page.evaluate("document.activeElement.tagName") != "BODY"


def test_report_accepts_unrounded_value(page, base_url):
    page.goto(base_url + FIXTURE)
    submit(page, "41.62")
    page.locator("dialog.um-badge-dialog").wait_for()
    stored = json.loads(page.evaluate("localStorage.getItem('um:the-unmatched:v1')"))
    assert stored["levels"]["1"]["answer"] == "42"


def test_third_wrong_try_gives_rounding_tip(page, base_url):
    page.goto(base_url + FIXTURE)
    for value in ("5", "6", "8"):
        submit(page, value)
        page.wait_for_timeout(150)
    text = page.locator(".um-feedback").inner_text()
    assert "Round to a whole number." in text
    assert "exactly" not in text


def test_partial_counts_distinct_items(page, base_url):
    page.goto(base_url + FIXTURE + "?level2")
    for typed, expected in (("H01,H02", "1 of your 2 is right."),
                            ("H01", "1 of your 1 is right. The answer has 2 in all."),
                            ("H01,H03,H07", "2 of your 3 are right. The answer has 2 in all."),
                            ("H07,H08", "None of your 2 are right.")):
        page.evaluate("document.querySelector('#um-report-2').closest('.um-report').querySelector('.um-feedback').textContent = ''")
        page.fill("#um-report-2", typed)
        page.locator("#um-report-2").press("Enter")
        page.wait_for_function("document.querySelector('#um-report-2').closest('.um-report').querySelector('.um-feedback').textContent !== ''")
        text = page.locator("#um-report-2").locator("xpath=ancestor::div[contains(@class,'um-report')]//p[contains(@class,'um-feedback')]").text_content()
        assert text.strip() == expected, (typed, text)
        assert "H01" not in text and "H03" not in text


def submit_level2(page, typed):
    fb = "document.querySelector('#um-report-2').closest('.um-report').querySelector('.um-feedback')"
    page.evaluate(f"{fb}.textContent = ''")
    page.fill("#um-report-2", typed)
    page.locator("#um-report-2").press("Enter")
    page.wait_for_function(f"{fb}.textContent !== ''")
    return page.evaluate(f"{fb}.textContent").strip()


def test_list_not_split_by_commas(page, base_url):
    """One typed item that is none of the answer's items: most likely IDs
    split by spaces, semicolons or "and". Say how to separate them, with
    made-up IDs, and nothing else."""
    page.goto(base_url + FIXTURE + "?level2")
    for typed in ("H01 H03", "H01;H03", "H01 and H03", "H07"):
        text = submit_level2(page, typed)
        assert text == "Separate the IDs with commas, like A, B, C.", (typed, text)
    # A single right item still gets the count
    assert submit_level2(page, "H01") == "1 of your 1 is right. The answer has 2 in all."


def test_list_repeated_item_still_right(page, base_url):
    page.goto(base_url + FIXTURE + "?level2")
    submit_level2(page, "h03, H01, H03")
    assert page.evaluate("document.querySelector('#um-report-2').closest('.um-report')"
                         ".classList.contains('is-solved')")
