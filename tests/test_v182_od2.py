"""OD2 tests for Minifolio: recipe and basing tip fixes, and the Edit details hint removed (new behaviour only).

1. A unit's Edit details heading has no grey hint line.
2. A sample of changed recipes and tips show the new text (green-scales, pitted-green-armour, light-rust, sea-waves, beach-shoreline).
3. A five step recipe (light-rust) and the six step pitted-green-armour (v185) in Colour ideas: 390, 360 and 320 px, dark and light, no sideways scroll, no control under 44 px.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
import test_v23 as u
from common import click_card_chip
from launch_helpers import quiet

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

        print("\n--- 1. Edit details has no hint ---")
        u.seed(page, settings=u.full_settings())
        u.open_unit(page, 2)
        summary = page.locator(f"{u.card(2)} details.edit-details > summary")
        check("the Edit details heading reads just that", summary.inner_text().strip() == "Edit details", summary.inner_text())
        check("there is no hint element under it", page.locator(".edit-details-hint").count() == 0)

        print("\n--- 2. Changed entries ---")
        t.load(page, recipes=t.RECIPES, units=t.UNITS)
        r = {x["key"]: x for x in page.evaluate("DETAIL_RECIPES")}
        gs = r["green-scales"]["steps"]
        check("green-scales: a thin black wash step 2 into the gaps", len(gs) == 5 and gs[1]["technique"] == "Wash" and gs[1]["note"] == "Thinly, into the gaps between scales." and gs[0]["note"] == "A few thin coats for a deep, even base.", gs[:2])
        pg = r["pitted-green-armour"]["steps"]
        check("pitted-green-armour: dark green wash after the base (six steps since v185, the khaki edge step was added)", len(pg) == 6 and pg[0]["note"] == "Several thin coats." and pg[1]["technique"] == "Wash" and pg[1]["note"] == "All over.", pg[:2])
        lr = r["light-rust"]["steps"]
        check("light-rust: a light silver dry brush after the layer", len(lr) == 5 and lr[3]["technique"] == "Dry brush" and lr[3]["note"] == "Light silver on the top edges." and lr[2]["note"] == "Back onto the raised areas.", lr[2:4])
        b = {x["key"]: x for x in page.evaluate("BASING_TIPS")}
        sw = b["sea-waves"]["paintSteps"]
        check("sea-waves: a dark brown rock base coat before the tan dry brush, six paint steps", len(sw) == 6 and sw[3]["technique"] == "Base coat" and sw[4]["note"] == "On the rock only.", sw[3:5])
        bs = b["beach-shoreline"]
        check("beach-shoreline: ripples first, putty listed, six materials", bs["howto"][0].startswith("For wind ripples, before any glue") and any(m.startswith("Putty") for m in bs["materials"]) and len(bs["materials"]) == 6, bs["materials"])

        print("\n--- 3. Five and six step recipes at phone widths ---")
        for width, height in ((390, 844), (360, 640), (320, 640)):
            for scheme in ("dark", "light"):
                c = browser.new_context(viewport={"width": width, "height": height}, service_workers="block", reduced_motion="reduce", color_scheme=scheme)
                pg2 = c.new_page()
                pg2.on("pageerror", lambda x: errors.append(str(x)))
                t.load(pg2, recipes=t.RECIPES, units=t.UNITS)
                t.edit_recipe(pg2, 106)
                t.open_panel(pg2)
                for key, steps in (("light-rust", 5), ("pitted-green-armour", 6)):   # one page per width and scheme: the same six pages as before v185
                    click_card_chip(pg2, f'#detail-chips [data-detail="{key}"]')
                    quiet(pg2)
                    rows = pg2.locator("#detail-list button.idea-pick")
                    small = pg2.evaluate("""() => [...document.querySelectorAll('#detail-list button, #detail-add-all')]
                        .filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.5).map(e => e.textContent.slice(0, 30))""")
                    check(f"{key} {width} px {scheme}: {steps} rows, no sideways scroll, no control under 44 px", rows.count() == steps and t.no_sideways(pg2) and not small, (rows.count(), small))
                c.close()
        browser.close()

    check("no page errors", not errors, errors)
    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)

if __name__ == "__main__":
    main()
