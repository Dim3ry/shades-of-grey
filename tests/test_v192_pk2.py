"""PK2 tests for Minifolio: the privacy page names the contact email and the Android app (new behaviour only).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, re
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
    # FE1: the address now also appears in the plain-text 12 months sentence, so it is in the page 3 times (one link)
    check("the email appears once as a mailto link", PAGE.count(MAIL) == 3 and PAGE.count('href="mailto:' + MAIL + '"') == 1, PAGE.count(MAIL))
    check("Who runs it names the form or the email",
          "use Give feedback (Tools and Settings, then Updates) or email" in PAGE)
    check("the two Android sentences are present",
          "The Android app is the same Minifolio as the website, wrapped so it can be installed from Google Play. It collects nothing extra." in PAGE
          and "Everything above also applies in the app: your collection stays on your device, and the only things received are the three services listed." in PAGE)
    # FE1: the date moved on again to 9 December (checked in test_v194_fe1); this check now only says it is no longer 1 December
    check("the date moved on from 1 December", "Last updated: " in PAGE and "1 December 2026" not in PAGE)
    check("no em dash on the page", "—" not in PAGE)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for w in (390, 360):
            page = browser.new_context(viewport={"width": w, "height": 800}, service_workers="block").new_page()
            page.on("pageerror", lambda x: errors.append(str(x)))
            page.goto(f"http://localhost:{PORT}/privacy.html")
            box = page.locator('a[href^="mailto:"]').bounding_box()
            check(f"{w}px: the email link is at least 44 px tall and the text is readable",
                  box and box["height"] >= 44 and page.locator('a[href^="mailto:"]').inner_text() == MAIL, box)
            check(f"{w}px: no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        # the feedback route still works exactly as before: the app's Give feedback link is untouched
        page.goto(f"http://localhost:{PORT}/")
        page.wait_for_load_state("load")
        check("Give feedback link is still in the app", page.locator("a:has-text('Give feedback')").count() >= 1)
        browser.close()
    check("no page errors", not errors, errors)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    raise SystemExit(0 if all(results) else 1)

main()
