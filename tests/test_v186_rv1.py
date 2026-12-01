"""v186 tests (chunk RV1): Your Palette remembers List or Swatches.
Run with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys, json
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t

results = []
def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

PAINTS = t.PAINTS[:3]
KEY = "shades-of-grey-settings"

def open_palette(page):
    page.click('nav button[data-tab="recipes"]')

def saved(page):
    return page.evaluate("k => (JSON.parse(localStorage.getItem(k)) || {}).paletteLayout", KEY)

def tiles(page):
    return page.locator(".swatch-tile").count()

def restore(page, data):
    page.set_input_files("#restore-file", files=[{"name": "b.json", "mimeType": "application/json", "buffer": json.dumps(data).encode()}])
    page.wait_for_selector("#dialog-yes", state="visible"); page.click("#dialog-yes"); page.wait_for_timeout(500)

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))

        print("\n--- 1. Default ---")
        t.load(page, paints=PAINTS, settings={"recipeView": "palette"}); open_palette(page)
        check("nothing saved shows Swatches", tiles(page) == 3)
        t.load(page, paints=PAINTS, settings={"recipeView": "palette", "paletteLayout": "bogus"}); open_palette(page)
        check("an unknown saved value shows Swatches", tiles(page) == 3)

        print("\n--- 2. Saved choice ---")
        page.click('#palette-layout [data-layout="list"]')
        check("List is saved with the other settings", saved(page) == "list", saved(page))
        page.reload(); t.app_ready(page); t.leave_launch(page); open_palette(page)
        check("List is still there after a reload", tiles(page) == 0 and page.locator("#paint-list .paint-head").count() == 3)
        page.click('#palette-layout [data-layout="swatches"]')
        page.reload(); t.app_ready(page); t.leave_launch(page); open_palette(page)
        check("and Swatches too", saved(page) == "swatches" and tiles(page) == 3)

        print("\n--- 3. Backup and restore ---")
        page.click('#palette-layout [data-layout="list"]')
        backup = page.evaluate("JSON.parse(JSON.stringify(backupData()))")
        check("a backup carries the choice", backup.get("paletteLayout") == "list", backup.get("paletteLayout"))
        page.click('#palette-layout [data-layout="swatches"]')
        page.click('nav button[data-tab="settings"]') if page.locator('nav button[data-tab="settings"]').count() else None
        restore(page, backup)
        check("restoring brings List back", saved(page) == "list", saved(page))
        old = {k: v for k, v in backup.items() if k != "paletteLayout"}
        restore(page, old)
        check("an older backup keeps the current choice", saved(page) == "list", saved(page))
        restore(page, dict(backup, paletteLayout="bogus"))
        check("an odd value in a backup is ignored", saved(page) == "list" and not errors, (saved(page), errors))

        print("\n--- 4. Paste import check list ---")
        page.evaluate("paletteLayout = 'swatches'; settings.paletteLayout = 'swatches'; saveSettings(); importReviewIds = [" + str(PAINTS[0]["id"]) + "]; renderPalette()")
        check("the check list shows as a list", tiles(page) == 0)
        check("and the saved choice is unchanged", saved(page) == "swatches", saved(page))
        check("no page errors", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
