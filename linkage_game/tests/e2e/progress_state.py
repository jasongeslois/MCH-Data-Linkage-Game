"""Test-only saved progress for the e2e tests. The answers are placeholders,
never the real ones (those live only in the browser after a real solve)."""
import json

STORE_KEY = "um:the-unmatched:v1"


def state(levels, bonus=False, skipped=(), asked=()):
    s = {"levels": {str(i): {"solved": True, "answer": "TEST", "evidence": f"Test evidence {i}",
                             "badge": "Join Inspector", "at": "2026-01-01T00:00:00Z"} for i in levels},
         "bonus": {}}
    if bonus:
        s["bonus"]["plot_twist"] = {"badge": "Plot Twist", "at": "2026-01-01T00:00:00Z"}
    for i in skipped:
        s["levels"][str(i)] = {"skipped": True, "at": "2026-01-01T00:00:00Z"}
    if asked:
        s["asked"] = {qid: True for qid in asked}    # dialogue questions answered
    return s


def inject(page, levels, bonus=False, skipped=(), asked=()):
    """Seed saved progress before any page script runs."""
    saved = json.dumps(json.dumps(state(levels, bonus, skipped, asked)))
    page.add_init_script(f"try {{ localStorage.setItem('{STORE_KEY}', {saved}); }} catch (e) {{}}")
