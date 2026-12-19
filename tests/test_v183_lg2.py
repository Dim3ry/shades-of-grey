"""LG2 tests for Minifolio: privacy wording for typed Gear items, and the label reader's licence notices (new behaviour only).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()

def main():
    priv = read("privacy.html")
    check("privacy has the new shop links sentence", "the name of the paint, Gear item or model you tapped a link or Find on" in priv)
    check("privacy no longer says Gear product type", "Gear product type" not in priv and "Gear product type" not in read("index.html"))
    check("privacy has a date (PK2 moved it on; the date itself is checked in test_v192_pk2)", "Last updated: " in priv)
    readme = read("ocr/README.md")
    names = ["zlib", "libpng", "libjpeg", "giflib", "libwebp"]
    for n in names:
        txt = read(f"ocr/LICENSE-{n}.txt")
        check(f"{n} licence file exists and is linked from the README", len(txt) > 500 and f"LICENSE-{n}.txt" in readme, len(txt))
    check("README says openlibm is not listed", "openlibm" in readme)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.goto("http://localhost:%s/" % os.environ.get("SOG_PORT", "8765"))
        page.wait_for_load_state("load")
        rows = page.evaluate("() => [...document.querySelectorAll('#credits-reader li')].map(li => [li.querySelector('strong').textContent.trim(), li.querySelector('a').getAttribute('href')])")
        hrefs = dict(rows)
        check("Credits lists the five new libraries with links to their files", all(hrefs.get(n) == f"ocr/LICENSE-{n}.txt" for n in names), rows)
        browser.close()
    check("no page errors", not errors, errors)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
