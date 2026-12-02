"""VN1 tests for Minifolio (public version numbers, launch is 1.0). New behaviour only: the mapping, the header tag, the Updates list."""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import version_helpers as vh
from launch_helpers import app_ready, quiet

URL = "http://localhost:" + os.environ.get("SOG_PORT", "8765")
results = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else detail)
    results.append(bool(ok))

CASES = [("v5", "0.0.5"), ("v99", "0.9.9"), ("v175", "0.17.5"), ("v180", "0.18.0"), ("v184", "0.18.4"), ("v188", "0.18.8"),
         ("v189", "1.0"), ("v190", "1.0.1"), ("v192", "1.0.3"), ("v19.1", "0.19.1")]

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 800})
    page.goto(URL)
    app_ready(page)
    quiet(page)
    got = page.evaluate("(cs) => cs.map(c => shownVersion(c[0]))", CASES)
    check("the mapping gives the shown numbers (0.x.y before launch, 1.0 at launch, 1.0.n after)", got == [c[1] for c in CASES], got)
    check("the python helper agrees with the app", [vh.shown(c[0]) for c in CASES] == [c[1] for c in CASES])
    check("the launch version is one named constant", page.evaluate("LAUNCH_VERSION") == 189)
    check("the app is on the launch version or a later one", int(vh.current()[1:]) >= 189, vh.current())
    shown = vh.shown(vh.current())
    check("the header tag shows the shown number", page.inner_text("#version-tag").strip() == shown, page.inner_text("#version-tag"))
    check("its screen reader label uses it", page.get_attribute("#version-tag", "aria-label") == shown + ", open Updates")
    check("the feedback link carries the shown number", page.evaluate("feedbackAddress()").endswith("?version=" + shown))
    page.evaluate("showTab('updates')")
    check("Updates says 'This is <shown>.'", page.inner_text("#version-note") == f"This is {shown}.")
    heads = page.eval_on_selector_all("#changelog h3", "els => els.map(e => e.textContent)")
    check("no heading in the Updates list shows a 'v' number", heads and not any(re.match(r"v\d", h) for h in heads), heads)
    if vh.current() == "v189":
        check("the newest heading is 1.0", heads[0].startswith("1.0"), heads[0])
    if vh.current() == "v189":
        check("the 1.0 entry has the chosen wording", "Minifolio 1.0 is here. Track your models, paints and recipes, with help close at hand." in page.inner_text("#changelog"))
    browser.close()
failed = results.count(False)
print(f"\n{len(results) - failed}/{len(results)} passed")
sys.exit(1 if failed else 0)
