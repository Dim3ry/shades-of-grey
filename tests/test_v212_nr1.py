"""NR1 (v212): New Recruit army lists (tests/new_recruit_tyranids.txt, a real export) are read.
Serve the repo first (run_all.py does), then: python3 tests/test_v212_nr1.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from launch_helpers import open_settings
import fold_opener

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

NR = open(os.path.join(HERE, "new_recruit_tyranids.txt"), encoding="utf-8").read()
APP = open(os.path.join(HERE, "real_40k_tyranids.txt"), encoding="utf-8").read()
AOS = """Sigmar test (1000 points)

Stormcast Eternals
Spearhead (1000 points)

Lord-Celestant (140 points)
  • 1x Runic hammer

Liberators (100 points)
  • 5x Liberator
    • 5x Warblade

Created with Warhammer Age of Sigmar: The App
"""

def read(page, text):
    page.evaluate("() => { document.getElementById('review')?.classList.add('hidden'); }")
    page.fill("#wh-text", text)
    page.click("#wh-read")
    page.wait_for_timeout(300)
    rows = page.evaluate("""() => [...document.querySelectorAll('#review-list .review-row')].map(r =>
        [r.querySelector('span').childNodes[0].textContent, Number(r.querySelector('input[type=number]').value)])""")
    return {"title": page.inner_text("#review-title") if rows else "", "summary": page.inner_text("#review-summary"),
            "faction": page.input_value("#wh-faction"), "rows": rows}

def fresh(b, width, scheme):
    page = b.new_page(viewport={"width": width, "height": 844}, color_scheme=scheme)
    fold_opener.open_cards_on_load(page)
    page.goto(BASE + "/manifest.json")
    page.evaluate("() => { localStorage.clear(); localStorage.setItem('mini-tracker-models', '[]'); }")
    page.goto(BASE + "/index.html")
    page.wait_for_timeout(300)
    open_settings(page)
    page.click("#wh-button")
    return page

with sync_playwright() as p:
    b = p.chromium.launch()
    page = fresh(b, 390, "dark")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    r = read(page, NR)
    names = [n for n, _ in r["rows"]]
    counts = dict()
    for n, c in r["rows"]: counts.setdefault(n, []).append(c)
    check("17 units", len(r["rows"]) == 17, len(r["rows"]))
    check("both Broodlords kept", counts.get("Broodlord") == [1, 1], counts.get("Broodlord"))
    check("Gargoyles 10 twice, Genestealers 10 twice", counts.get("Gargoyles") == [10, 10] and counts.get("Genestealers") == [10, 10])
    check("Hormagaunts 10, Leapers 3", counts.get("Hormagaunts") == [10] and counts.get("Von Ryan's Leapers") == [3])
    check("Zoanthropes 6", counts.get("Zoanthropes") == [6], counts.get("Zoanthropes"))
    check("the rest are 1 model", all(counts[n] == [1] * len(counts[n]) for n in ("Hive Tyrant", "Neurotyrant", "Exocrine", "Lictor", "Biovores", "Norn Emissary")))
    check("faction is Tyranids", r["faction"] == "Tyranids", r["faction"])
    check("list name is Tyranids, Invasion Fleet", r["title"] == "Check your army list" and '"Tyranids, Invasion Fleet"' in r["summary"], r["summary"])
    check("no points, bullets or plus signs in rows", not any(re.search(r"pts|points|•|\+|&|Warlord|newrecruit", n, re.I) for n in names), names)
    check("no 'Not read' for a clean export", "Not read" not in page.inner_text("#review"), page.inner_text("#review-not-read"))
    check("no sideways scroll at 390", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    # no detachment line: just the faction
    r2 = read(page, "+++++++++++++++\n+ FACTION KEYWORD: Xenos - Tyranids\n+++++++++++++++\n\nLictor (60 pts)\n• 1x Lictor claws and talons\n")
    check("no detachment: list name is just the faction", '"Tyranids"' in r2["summary"] and len(r2["rows"]) == 1, r2["summary"])

    # the Warhammer app list and an Age of Sigmar list read as before
    r3 = read(page, APP)
    check("Warhammer app list still reads (17 units, Tyranids)", len(r3["rows"]) == 17 and r3["faction"] == "Tyranids" and '"Experiment"' in r3["summary"], r3["summary"])
    r4 = read(page, AOS)
    check("Age of Sigmar list still reads", [x[0] for x in r4["rows"]] == ["Lord-Celestant", "Liberators"] and r4["rows"][1][1] == 5 and r4["faction"] == "Stormcast Eternals", r4)
    check("Age of Sigmar game still found", page.input_value("#wh-game") == "Age of Sigmar", page.input_value("#wh-game"))

    # rubbish still gets the message
    page.evaluate("() => { document.getElementById('review')?.classList.add('hidden'); }")
    page.fill("#wh-text", "hello there")
    page.click("#wh-read")
    page.wait_for_timeout(300)
    check("rubbish gives the message", "doesn't look like an exported army list" in page.inner_text("body"))
    check("no console errors", not errors, errors)
    page.close()

    for width, scheme in ((360, "light"), (390, "light"), (360, "dark")):
        pg = fresh(b, width, scheme)
        read(pg, NR)
        check(f"review fits at {width} {scheme}", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        pg.close()
    b.close()

print("FAILED: " + ", ".join(failed) if failed else "All passed")
sys.exit(1 if failed else 0)
