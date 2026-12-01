"""OD3 tests for Minifolio: pitted-green-armour gets a last khaki edge step (new behaviour only).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t

results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        t.load(page, recipes=t.RECIPES, units=t.UNITS)
        r = {x["key"]: x for x in page.evaluate("DETAIL_RECIPES")}
        s = r["pitted-green-armour"]["steps"]
        check("six steps", len(s) == 6, len(s))
        check("the brown wash note no longer mentions khaki", s[4]["technique"] == "Wash" and s[4]["note"] == "Into panel lines and pits." and "khaki" not in s[4]["note"], s[4])
        check("the last step is a pale khaki edge highlight, one coat, straight from the pot",
              s[5]["technique"] == "Edge highlight" and s[5]["note"] == "On the top edges." and s[5]["coats"] == 1 and s[5]["mix"] == 100 and "khaki" in s[5]["look"], s[5])
        browser.close()

    check("no page errors", not errors, errors)
    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)

if __name__ == "__main__":
    main()
