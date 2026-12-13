"""T24: withdrawing consent in the app takes no more steps than giving it.

Control:          DPDP-Act-S6(4), with Rule 3(c)(i)
What is checked:  The app stand-in (app-standin/index.html) is opened in a real browser
                  (Chromium, driven by Playwright). Two journeys are walked, from the home
                  screen, counting every tap and every character typed:
                    consent      Offers > tick "Send me offers" > Agree
                    withdrawal   Profile > Privacy > Withdraw (the path the notice gives)
                  Ease is judged by four rules:
                    1. the withdrawal needs no more taps than the consent did;
                    2. it needs nothing typed (no reason, no form);
                    3. the request the app sends passes the consent service's own check;
                    4. the person is told, on the same screen, what changes (from the plan).
                  The same journeys are then walked on the hard variant (a form, a reason and
                  an "are you sure" screen), which the rules must reject. A check that cannot
                  fail proves nothing; this one is shown to fail.
Pass means:       In the design Fernleaf ships, withdrawing is as easy as consenting, and the
                  test can tell an easy design from a hard one.
Fail means:       Withdrawal is harder than consent, which Section 6(4) does not allow.
Evidence stored:  Locally (offline test, also run in GitHub Actions).
Who runs it:      Anyone with the browser installed (python -m playwright install chromium);
                  GitHub Actions on every pull request.
When:             Release 5, Steps 1 and 8; after every change to the app's consent screens. A
                  company runs the same kind of test against its real app.
Changes AWS:      No.

What this does not prove: the stand-in is not Fernleaf's real app, and counting taps is a
measure of ease, not the whole of it. People still review every consent and withdrawal screen
before release (wording, contrast, where the link sits), as the Release 4 guide says.
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "consent"))

import consent_rules as rules  # noqa: E402

APP = ROOT / "app-standin"
PLAN_FILE = ROOT / "services" / "consent" / "withdrawal_plan.json"


class Counter:
    """Wraps the page so that every tap and every typed character is counted."""

    def __init__(self, page):
        self.page, self.taps, self.typed = page, 0, 0

    def tap(self, selector):
        self.page.click(selector)
        self.taps += 1

    def type(self, selector, text):
        self.page.fill(selector, text)
        self.typed += len(text)


def _serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    """Serve the stand-in and the real withdrawal plan on a free local port."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def do_GET(self):
            if self.path.split("?")[0].endswith("/withdrawal_plan.json"):
                body = PLAN_FILE.read_bytes()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                          functools.partial(Handler, directory=str(APP)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/index.html"


def journeys(browser, url: str, hard: bool) -> dict:
    page = browser.new_page()
    page.goto(url + ("?variant=hard" if hard else ""))
    # Wait until the app has its withdrawal plan, which it loads in the background. Without
    # this, a slow first start of the browser lets the taps run before the app can show what
    # withdrawing changes, and the test fails for a reason that is not the app's design.
    page.wait_for_function("() => window.planReady === true", timeout=60000)

    c = Counter(page)
    c.tap("#offers-card")
    c.tap("#offers-tick")
    c.tap("#offers-agree")
    consent = {"taps": c.taps, "typed": c.typed}

    page.click("#nav-home")   # back to the start; not counted
    w = Counter(page)
    if hard:
        w.tap("#nav-profile")
        w.tap("#settings-link")
        w.tap("#settings-privacy")
        w.tap("#hard-request")
        page.select_option("#hard-purpose", "marketing-offers")
        w.taps += 1
        w.type("#hard-reason", "I no longer want offers")
        w.tap("#hard-submit")
        w.tap("#hard-yes")
    else:
        w.tap("#nav-profile")
        w.tap("#privacy-link")
        w.tap("#withdraw-marketing-offers")
    sent = page.evaluate("() => window.sent")
    told = page.text_content("#told") or ""
    page.close()
    body = next((s["body"] for s in sent if s["path"] == "/withdrawals"), None)
    plan = json.loads(PLAN_FILE.read_text("utf-8"))
    refusals = rules.check_withdrawal(body, plan)[0] if body else ["nothing sent"]
    consequence = plan["purposes"]["marketing-offers"]["consequence"]["en"]
    return {"consent": consent, "withdrawal": {"taps": w.taps, "typed": w.typed},
            "check": "passes" if not refusals else refusals[0],
            "told": consequence in told}


def easy(j: dict) -> bool:
    return (j["withdrawal"]["taps"] <= j["consent"]["taps"] and j["withdrawal"]["typed"] == 0
            and j["check"] == "passes" and j["told"])


def test_t24_withdrawal_as_easy_as_consent(record):
    sync_api = pytest.importorskip("playwright.sync_api")
    srv, url = _serve()
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception as e:  # noqa: BLE001
                pytest.fail("The browser is not installed. Run: python -m playwright install "
                            f"chromium ({type(e).__name__})")
            shipped = journeys(browser, url, hard=False)
            hard = journeys(browser, url, hard=True)
            browser.close()
    finally:
        srv.shutdown()

    ok = easy(shipped) and not easy(hard)
    response = (f"shipped design: consent {shipped['consent']['taps']} taps, withdrawal "
                f"{shipped['withdrawal']['taps']} taps and {shipped['withdrawal']['typed']} "
                f"characters typed, request {shipped['check']}, consequence shown "
                f"{shipped['told']}; hard design: withdrawal {hard['withdrawal']['taps']} taps "
                f"and {hard['withdrawal']['typed']} characters typed, judged "
                f"{'easy' if easy(hard) else 'not easy'}")
    record("DPDP-Act-S6(4)", "t24-withdrawal-as-easy-as-consent",
           "Walk the consent and withdrawal journeys in the app stand-in, in a real browser",
           response, "PASS" if ok else "FAIL", account="offline")
    assert ok, response
