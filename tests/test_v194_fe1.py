"""FE1 tests for Minifolio: the privacy page matches the feedback form, which no longer asks for an email (new behaviour only).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = os.environ.get("SOG_PORT", "8765")
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

PAGE = open(os.path.join(ROOT, "privacy.html"), encoding="utf-8").read()
MAIL = "minifolio.app.help@gmail.com"

def main():
    check("Tally line says the form does not ask for an email",
          "Tally stores your answers and the app version. The form does not ask for your email." in PAGE)
    check("no optional email wording is left", "if you choose to give one" not in PAGE and "your email if" not in PAGE)
    check("replies are used only to fix and improve, with no reply-to-you wording",
          "Replies are used only to fix and improve Minifolio. They are deleted after 12 months, or sooner if you ask." in PAGE
          and "reply to you" not in PAGE)
    check("the new email-keeping sentence follows the contact line",
          f'{MAIL}</a>. If you email {MAIL}, I keep your email address and message only to reply, and delete them after 12 months.' in PAGE)
    check("rights, complaints and under-13 lines are still there",
          "<strong>Your rights.</strong>" in PAGE and "<strong>Complaints.</strong>" in PAGE and "<strong>Children.</strong>" in PAGE)
    # MF1: the date moved on to 10 December (checked in test_v196); this check now only says it is no longer the 8 December of before FE1
    check("the last updated date moved on from 8 December 2026", "Last updated: " in PAGE and "8 December 2026" not in PAGE)
    check("no em dash on the page", "—" not in PAGE)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for scheme in ("dark", "light"):
            for w in (320, 360, 390, 1280):
                page = browser.new_context(viewport={"width": w, "height": 800}, color_scheme=scheme, service_workers="block").new_page()
                page.on("pageerror", lambda x: errors.append(str(x)))
                page.goto(f"http://localhost:{PORT}/privacy.html")
                box = page.locator('a[href^="mailto:"]').bounding_box()
                check(f"{w}px {scheme}: no sideways scroll, email link 44 px or more tall",
                      page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth") and box and box["height"] >= 44, box)
        # offline after one visit: the service worker saved the page
        ctx = browser.new_context(viewport={"width": 390, "height": 800})
        page = ctx.new_page()
        page.goto(f"http://localhost:{PORT}/")
        page.evaluate("() => navigator.serviceWorker.ready.then(() => true)")
        page.wait_for_timeout(2500)
        page.goto(f"http://localhost:{PORT}/privacy")
        ctx.set_offline(True)
        page.reload()
        check("privacy page opens offline after a visit and shows the new line", "does not ask for your email" in page.inner_text("body"))
        browser.close()
    check("no page errors", not errors, errors)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    raise SystemExit(0 if all(results) else 1)

main()
