"""HC1 tests for Minifolio: the Help contact line gives the email (new behaviour only).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
from launch_helpers import wait_settled

results = []
MAIL = "minifolio.app.help@gmail.com"

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for scheme in ("dark", "light"):
            for w in (390, 360):
                page = browser.new_context(viewport={"width": w, "height": 844}, color_scheme=scheme,
                                           service_workers="block", reduced_motion="reduce").new_page()
                page.on("pageerror", lambda x: errors.append(str(x)))
                t.load(page, settings={"examplesChecked": True}, launch=True)
                page.click('.tabs button[data-tab="settings"]')
                wait_settled(page)
                page.click('#more-seg button[data-page="help"]')
                wait_settled(page)
                li = page.locator("#view-help li:has(> strong:text-is('Contact:'))")
                page.evaluate("() => { let n = document.querySelector('a.help-mail'); while (n) { if (n.tagName === 'DETAILS') n.open = true; n = n.parentElement; } }")
                link = li.locator('a[href="mailto:' + MAIL + '"]')
                tag = f"{w}px {scheme}"
                check(f"{tag}: Contact line has the email once as a mailto link", li.count() == 1 and link.count() == 1
                      and li.inner_text().count(MAIL) == 1, li.count())
                text = li.inner_text()
                check(f"{tag}: wording keeps Give feedback and has no em dash",
                      "Give feedback" in text and "Settings → Updates, or email " + MAIL in text and "—" not in text, text)
                link.scroll_into_view_if_needed()
                box = link.bounding_box()
                check(f"{tag}: the link is 44 px tall or more and visible", box and box["height"] >= 44, box)
                check(f"{tag}: no sideways scroll",
                      page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        browser.close()
    check("no page errors", not errors, errors)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    raise SystemExit(0 if all(results) else 1)

main()
