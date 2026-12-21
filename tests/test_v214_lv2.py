"""LV2 (v214): Compare only follow-ups. New order (Missing, Needs painting, Ready), an "Add missing to wish list" button, and the summary
following the person's own stage names, stage count and "Done starts at".
Serve the repo first (run_all.py does), then: python3 tests/test_v214_lv2.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from common import paste_army_list
from launch_helpers import leave_launch
import fold_opener

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

def unit(i, name, stage, count, each=None):
    u = {"id": i, "name": name, "hobby": "", "faction": "", "stage": stage, "count": count, "repaint": False,
         "added": "2026-12-01", "log": [["2026-12-01", min(stage, 1)]]}
    if each:
        u["each"] = True; u["stages"] = each; u["stage"] = min(each); u["log"] = [["2026-12-01", 0]]
    return u

def wish(i, name, count=1):
    return {"id": i, "name": name, "count": count, "game": "", "faction": "", "really": False, "note": "", "added": "2026-12-01"}

def load(b, text, owned, settings=None, width=390, scheme="dark"):
    """A page with the units and settings saved, the pasted text read, and Compare only chosen."""
    page = b.new_page(viewport={"width": width, "height": 844}, color_scheme=scheme)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    fold_opener.open_cards_on_load(page)
    page.goto(BASE + "/manifest.json")
    page.evaluate("(a) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', a[0]); if (a[1]) localStorage.setItem('shades-of-grey-settings', a[1]); }",
                  [json.dumps(owned), json.dumps(settings) if settings else ""])
    page.goto(BASE + "/index.html")
    page.wait_for_timeout(300)
    leave_launch(page)
    page.click('.tabs button[data-tab="units"]')
    paste_army_list(page)   # the + Add sheet's Paste army list row
    page.fill("#wh-text", text)
    page.evaluate("() => document.getElementById('wh-read').click()")
    page.wait_for_selector("#review:not(.hidden)")
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"compare\"]').click()")
    page.wait_for_selector("#review-compare:not(.hidden)")
    return page

def headings(page):
    return page.evaluate("() => [...document.querySelectorAll('#review-compare h3')].map(h => h.textContent)")

def rows(page, title):
    return page.evaluate("""(t) => { const g = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === t);
        return g ? [...g.querySelectorAll('.cmp-row')].map(r => [r.querySelector('span').childNodes[0].textContent, r.querySelector('.cmp-n').textContent]) : []; }""", title)

def summary(page):
    """Ready names, and Needs painting as [(heading, dot colour, [names])] in the order shown."""
    return page.evaluate("""() => {
        const ready = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === 'Ready');
        const paint = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === 'Needs painting');
        const names = (ul) => [...ul.querySelectorAll('.cmp-row')].map(r => r.querySelector('span').childNodes[0].textContent);
        const groups = [];
        if (paint) for (const h of paint.querySelectorAll('h4')) groups.push([h.textContent, getComputedStyle(h.querySelector('.dot')).backgroundColor, names(h.nextElementSibling)]);
        return { ready: ready ? names(ready) : [], paint: groups, total: document.getElementById('review-summary').textContent };
    }""")

def fits(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth") and \
        page.evaluate("() => [...document.querySelectorAll('#review-compare button')].every(x => x.getBoundingClientRect().height >= 43.5)")

def rgb(hex_):
    return "rgb(%d, %d, %d)" % tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))

def stored(page):
    return page.evaluate("() => JSON.parse(localStorage.getItem('shades-of-grey-settings') || '{}').modelWishes || []")

def toast(page):
    return page.inner_text("#toast-text") if page.is_visible("#toast-text") else ""

LIST = "10x Alpha Squad\n5x Bravo Squad\n8x Charlie Squad\n4x Delta Squad\n6x Echo Squad"
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- 1. order, the button and Undo ----
    # Alpha: done, all 10 = Ready. Bravo: part painted, 5 = Needs painting. Charlie: done but 3 of 8 = Missing 5 of 8. Delta, Echo: not owned.
    owned = [unit(1, "Alpha Squad", 5, 10), unit(2, "Bravo Squad", 3, 5), unit(3, "Charlie Squad", 5, 3)]
    page = load(b, LIST, owned)
    check("order: Missing, then Needs painting, then Ready", headings(page) == ["Missing", "Needs painting", "Ready"], headings(page))
    top = page.evaluate("() => [document.getElementById('review-summary'), ...document.querySelectorAll('#review-compare h3')].map(e => Math.round(e.getBoundingClientRect().top))")
    check("the totals line is above all of them", top == sorted(top) and len(set(top)) == 4, top)
    check("Missing rows", rows(page, "Missing") == [["Charlie Squad", "5 of 8"], ["Delta Squad", "4"], ["Echo Squad", "6"]], rows(page, "Missing"))
    btns = page.evaluate("() => [...document.querySelectorAll('#review-compare .cmp-group:first-child button')].map(x => [x.textContent, Math.round(x.getBoundingClientRect().top), Math.round(x.getBoundingClientRect().height)])")
    # WL1b (v224): the button now carries the number of wishes pressing it adds, so its words end in a count.
    check("Add missing to wish list sits under Copy missing as text, 44 px tall",
          [x[0] for x in btns] == ["Copy missing as text", "Add missing to wish list (3)"] and btns[1][1] > btns[0][1] and all(x[2] >= 44 for x in btns), btns)
    before = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(200)
    w = stored(page)
    check("the three missing units were added with the missing number as the count",
          [(x["name"], x["count"]) for x in w] == [("Charlie Squad", 5), ("Delta Squad", 4), ("Echo Squad", 6)], w)
    check("each new wish has exactly the fields a hand-added one has",
          all(sorted(x) == ["added", "count", "faction", "game", "id", "name", "note", "really"] and x["really"] is False and x["note"] == "" for x in w)
          and len({x["id"] for x in w}) == 3, w)
    check("message: Added 3, with Undo showing", toast(page) == "Added 3." and page.is_visible("#toast-undo"), toast(page))
    after = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    changed = page.evaluate("""(a) => { const x = Object.fromEntries(JSON.parse(a[0])), y = Object.fromEntries(JSON.parse(a[1]));
        return Object.keys({ ...x, ...y }).filter(k => x[k] !== y[k]); }""", [before, after])
    s_before = json.loads(dict(json.loads(before)).get("shades-of-grey-settings", "{}"))
    s_after = json.loads(dict(json.loads(after))["shades-of-grey-settings"])
    s_after.pop("modelWishes", None); s_before.pop("modelWishes", None)
    check("only the wish list was written: the collection and every other setting are as they were",
          changed == ["shades-of-grey-settings"] and s_before == s_after, (changed, s_before, s_after))
    check("the list on screen is unchanged and still Compare only", headings(page) == ["Missing", "Needs painting", "Ready"] and page.is_visible("#review-compare"))
    page.click("#toast-undo")
    page.wait_for_timeout(200)
    check("Undo removes exactly what was added", stored(page) == [], stored(page))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(200)
    # how a hand-added one looks: add one through the form and compare the field names and types
    page.click("#review-cancel")
    page.evaluate("() => { document.querySelector('.tabs button[data-tab=\"units\"]').click(); setModelsView('wishes'); }")
    page.click("#wish-add")
    page.fill(".wish-form .w-name", "Hand Made")
    page.click(".wish-form button[type=submit]")
    page.wait_for_timeout(200)
    w = stored(page)
    mine, hand = w[0], w[-1]
    check("a hand-added wish has the same fields and kinds as the button's",
          sorted(mine) == sorted(hand) and all(type(mine[k]) is type(hand[k]) for k in mine) and hand["name"] == "Hand Made", (mine, hand))
    shown = page.evaluate("() => [...document.querySelectorAll('#wish-list .wish-row')].map(r => [r.querySelector('.wish-name').textContent, r.querySelector('.wish-sub').textContent])")
    check("they show in Models, Wishlist like any other", ["Delta Squad", "4 models"] in shown and ["Hand Made", "1 model"] in shown, shown)
    page.evaluate("() => openShopping('wishlist')")
    page.wait_for_timeout(150)
    finds = page.evaluate("() => [document.querySelectorAll('#shop-wish-panel .wish-row').length, document.querySelectorAll('#shop-wish-panel .shop-find').length]")
    check("shop links are on: every wish in Shopping has its Find link", finds[0] == 4 and finds[1] == 4, finds)
    page.close()

    # ---- 2. a name already on the wish list is skipped (exact and close), and shop links off ----
    seeded = {"modelWishes": [wish(1, "delta squad", 2), wish(2, "Echo", 3)], "hideShopLinks": True}
    page = load(b, LIST, owned, seeded)
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(200)
    w = stored(page)
    check("only the one that was not there is added; the others keep their own counts",
          [(x["name"], x["count"]) for x in w] == [("delta squad", 2), ("Echo", 3), ("Charlie Squad", 5)], w)
    check("message counts both", toast(page) == "Added 1. 2 were already on your wish list.", toast(page))
    page.click("#toast-undo")
    page.wait_for_timeout(200)
    check("Undo takes out only the new one", [x["name"] for x in stored(page)] == ["delta squad", "Echo"], stored(page))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(200)
    # WL1b (v224): once everything is on the wish list the button is replaced by a line, so there is nothing to press a second time
    # (the old "Nothing added" message after a second press can no longer be reached from this screen).
    check("pressing again is not possible: the button is gone, a short line is there, and nothing more was added",
          page.locator("#review-compare .cmp-wish").count() == 0 and page.inner_text("#review-compare .cmp-wish-none") == "All on your wish list." and len(stored(page)) == 3, toast(page))
    page.click("#review-cancel")
    page.evaluate("() => openShopping('wishlist')")
    page.wait_for_timeout(150)
    finds = page.evaluate("() => [document.querySelectorAll('#shop-wish-panel .wish-row').length, document.querySelectorAll('#shop-wish-panel .shop-find').length]")
    check("shop links are off: the wishes show with no Find link", finds == [3, 0], finds)
    page.close()

    # ---- 3. nothing missing: no button ----
    everything = [unit(1, "Alpha Squad", 5, 10), unit(2, "Bravo Squad", 3, 5), unit(3, "Charlie Squad", 5, 8), unit(4, "Delta Squad", 5, 4), unit(5, "Echo Squad", 2, 6)]
    page = load(b, LIST, everything)
    check("nothing missing: the line says so and there is no wish list button",
          rows(page, "Missing") == [] and page.inner_text("#review-compare .cmp-group:first-child p") == "Nothing is missing."
          and page.locator("#review-compare .cmp-wish").count() == 0 and page.locator("#review-compare .cmp-copy").count() == 0, headings(page))
    check("headings with nothing under them are left out", headings(page) == ["Missing", "Needs painting", "Ready"] and rows(page, "Ready") == [["Alpha Squad", "10 models"], ["Charlie Squad", "8 models"], ["Delta Squad", "4 models"]], rows(page, "Ready"))
    page.close()

    # ---- 4. the same unit twice becomes one wish; the wish list limit ----
    full = {"modelWishes": [wish(i, "Pad %d" % i) for i in range(1, 1999)]}   # 1998 wishes: room for two
    page = load(b, "4x Foxtrot\n3x Foxtrot\n2x Golf\n2x Hotel", [], full)
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(300)
    w = stored(page)
    check("the same unit twice is one wish with the counts added up", [(x["name"], x["count"]) for x in w[-2:]] == [("Foxtrot", 7), ("Golf", 2)], w[-2:])
    check("the wish list holds 2,000: the first two fit, the third is not added and the message says so",
          len(w) == 2000 and toast(page) == "Added 2. 1 didn't fit: the wish list holds 2,000.", (len(w), toast(page)))
    page.click("#toast-undo")
    page.wait_for_timeout(300)
    check("Undo from a full list takes out just those two", len(stored(page)) == 1998 and stored(page)[-1]["name"] == "Pad 1998", len(stored(page)))
    page.close()

    # ---- 5. the person's own stages ----
    LIST6 = "5x Alpha\n5x Bravo\n5x Charlie\n5x Delta\n5x Echo\n5x Foxtrot"
    seven = ["Box", "Clipped", "Black", "Base", "Layers", "Shaded", "Finished"]
    on7 = [unit(1, "Alpha", 0, 5), unit(2, "Bravo", 1, 5), unit(3, "Charlie", 2, 5), unit(4, "Delta", 3, 5),
           unit(5, "Echo", 6, 5, each=[6, 6, 6, 6, 1]),   # tracked model by model: counts at its lowest, "Clipped"
           unit(6, "Foxtrot", 6, 5)]
    colours = ["#ff6b6b", "#ffd166", "#06d6a0", "#4cc9f0", "#c77dff", "#f4a261", "#90be6d"]
    # renamed, own colours, Done starts at "Base"
    page = load(b, LIST6, on7, {"stages": seven, "doneFrom": 3, "useCustom": True, "customColours": colours})
    s = summary(page)
    check("renamed stages: Needs painting headings are the person's names, furthest along first, in their colours",
          [g[0] for g in s["paint"]] == ["Black", "Clipped", "Box"] and [g[1] for g in s["paint"]] == [rgb(colours[2]), rgb(colours[1]), rgb(colours[0])], s["paint"])
    check("renamed stages: the unit tracked model by model has its one Clipped model under Clipped (LV3: each model counts at its own stage)", s["paint"][1][2] == ["Bravo", "Echo"], s["paint"])
    # LV3 (v228): Echo is tracked model by model ([6, 6, 6, 6, 1]), so its 4 Finished models are Ready and its 1 Clipped model needs painting.
    check("Done starts at Base: Delta, Echo (its 4 Finished models) and Foxtrot are Ready", s["ready"] == ["Delta", "Echo", "Foxtrot"], s["ready"])
    page.close()
    # the same collection with Done moved up to "Shaded"
    page = load(b, LIST6, on7, {"stages": seven, "doneFrom": 5, "useCustom": True, "customColours": colours})
    s = summary(page)
    check("Done moved to Shaded: Delta now needs painting under Base; Echo's 4 Finished models and Foxtrot are Ready",
          s["ready"] == ["Echo", "Foxtrot"] and [g[0] for g in s["paint"]] == ["Base", "Black", "Clipped", "Box"] and s["paint"][0][2] == ["Delta"], s)
    page.close()
    # a Done setting the list can't hold: 99 is the last stage, 0 is the second
    page = load(b, LIST6, on7, {"stages": seven, "doneFrom": 99})
    check("Done starts at 99 on 7 stages means the last stage", summary(page)["ready"] == ["Echo", "Foxtrot"] and len(summary(page)["paint"]) == 4, summary(page))
    page.close()
    page = load(b, LIST6, on7, {"stages": seven, "doneFrom": 0})
    check("Done starts at 0 means the second stage (the first can't be Done)", summary(page)["ready"] == ["Bravo", "Charlie", "Delta", "Echo", "Foxtrot"], summary(page))
    page.close()
    # a shorter list. Delta (stage 9) and Foxtrot (stage 5) are past the end of 3 stages
    three = [unit(1, "Alpha", 0, 5), unit(2, "Bravo", 1, 5), unit(3, "Charlie", 2, 5), unit(4, "Delta", 9, 5),
             unit(5, "Echo", 2, 5, each=[2, 2, 2, 2, 1]), unit(6, "Foxtrot", 5, 5)]
    page = load(b, LIST6, three, {"stages": ["Raw", "Started", "Finished"], "doneFrom": 2})
    s = summary(page)
    check("a shorter list: Charlie and Echo's 4 Finished models are Ready, the rest are grouped under Started and Raw", s["ready"] == ["Charlie", "Echo"] and [g[0] for g in s["paint"]] == ["Started", "Raw"], s)
    check("a unit saved past the end of the list is treated as the first stage (as the Models tab does), and nothing breaks",
          s["paint"][1][2] == ["Alpha", "Delta", "Foxtrot"] and s["paint"][0][2] == ["Bravo", "Echo"] and s["total"] == "You have 30 of the 30 models this list needs.", s)
    page.close()
    # a longer list (10 stages, one long name), phone width, light and dark
    ten = ["Unboxed", "Cleaned", "Built", "Primed", "Base coats", "Shading", "Highlights and edge glazing complete", "Details", "Based", "Varnished"]
    c10 = ["#ff6b6b", "#ffd166", "#06d6a0", "#4cc9f0", "#c77dff", "#f4a261", "#e9c46a", "#90be6d", "#f72585", "#4895ef"]
    on10 = [unit(1, "Alpha", 9, 5), unit(2, "Bravo", 8, 5), unit(3, "Charlie", 7, 5), unit(4, "Delta", 6, 5), unit(5, "Echo", 1, 5), unit(6, "Foxtrot", 0, 5)]
    page = load(b, LIST6, on10, {"stages": ten, "doneFrom": 8, "useCustom": True, "customColours": c10}, width=360)
    s = summary(page)
    check("a longer list: Done starts at stage 9 of 10, headings and colours follow",
          s["ready"] == ["Alpha", "Bravo"] and [g[0] for g in s["paint"]] == [ten[7], ten[6], ten[1], ten[0]]
          and [g[1] for g in s["paint"]] == [rgb(c10[7]), rgb(c10[6]), rgb(c10[1]), rgb(c10[0])], s)
    check("10 stages, long name, 360 px dark: no sideways scroll and tap targets 44 px", fits(page))
    page.close()
    page = load(b, LIST6, on10, {"stages": ten, "doneFrom": 8}, width=360, scheme="light")
    check("10 stages, long name, 360 px light: no sideways scroll and tap targets 44 px", fits(page))
    page.close()

    check("no console errors", not errors, errors)
    b.close()

print("FAILED: " + ", ".join(failed) if failed else "All passed")
sys.exit(1 if failed else 0)
