"""Play-test the game the way a new user gets it: from a downloaded copy.

Starts launch.R in the given game folder (with Rscript, or with source() from
an R session, as the README's download lines do), waits for its address, then
in a real browser: the title and ending pages draw, Level 1's first exercise
runs R code in the browser and is graded "Correct", and closing the tab stops
the launcher by itself.

Usage: python check_download.py GAME_FOLDER [rscript|source]
"""
import os
import re
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright

game = os.path.abspath(sys.argv[1])
how = sys.argv[2] if len(sys.argv) > 2 else "rscript"
if how == "rscript":
    cmd = ["Rscript", "launch.R", "--no-browser"]
    cwd = game
else:  # the README's last line: source() the file from somewhere else
    path = os.path.join(game, "launch.R").replace("\\", "/")
    cmd = ["Rscript", "-e", f'source("{path}")', "--args", "--no-browser"]
    cwd = os.path.expanduser("~")

proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, encoding="utf-8", errors="replace")
log, url = [], None
found = threading.Event()


def pump():
    global url
    for line in proc.stdout:
        log.append(line)
        print("  R>", line.rstrip(), flush=True)
        m = re.search(r"running at (http://127\.0\.0\.1:\d+/)", line)
        if m:
            url = m.group(1)
            found.set()


threading.Thread(target=pump, daemon=True).start()
if not found.wait(600):
    proc.kill()
    sys.exit("FAIL: the launcher never printed its address")
print("launcher up at", url, flush=True)

with sync_playwright() as p:
    exe = os.environ.get("CHROMIUM_PATH")
    browser = p.chromium.launch(**({"executable_path": exe} if exe else {}))
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(url)
    page.locator(".um-title-art svg.um-sprite").wait_for(timeout=30_000)
    assert "Not found" not in page.content()[:2000], "title page says Not found"
    print("ok: title page draws", flush=True)

    page.goto(url + "ending.html")
    page.locator(".um-thanks-art svg.um-sprite").wait_for(timeout=30_000)
    print("ok: ending page and closing picture draw", flush=True)

    page.goto(url + "levels/level-1.html")
    t0 = time.time()
    page.locator("#step2 .exercise-editor-btn-run-code:not(.disabled)").wait_for(timeout=240_000)
    print(f"ok: R (webR) loaded in the browser after {time.time() - t0:.0f} s", flush=True)
    code = page.locator("#step2 .cm-content").evaluate("n => n.cmView.view.state.doc.toString()")
    page.locator("#step2 .cm-content").click()
    page.keyboard.press("Meta+A" if sys.platform == "darwin" else "Control+A")
    page.keyboard.insert_text(code.replace("___", "stay_id", 1))
    page.locator("#step2 .exercise-editor-btn-run-code").click()
    graded = page.locator("#step2 .exercise-grade.alert-success")
    graded.wait_for(timeout=90_000)
    assert "Correct" in graded.inner_text()
    print("ok: Level 1 exercise ran and was graded Correct", flush=True)
    assert not errors, f"page errors: {errors}"

    page.close()
    t0 = time.time()
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
        sys.exit("FAIL: the launcher kept running after the tab closed")
    browser.close()
print(f"ok: launcher stopped {time.time() - t0:.0f} s after the tab closed (exit {proc.returncode})")
assert proc.returncode == 0, "".join(log[-20:])
assert any("has stopped" in l for l in log)
print("PASS")
