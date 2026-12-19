# TR3 (v219): the "Show me around" tour visits Nexus straight after Models.
# Checks the new order only: the seven sections as Models, Nexus, Painting, Mentor, Shopping, Settings, Updates; the Nexus step's screen, ring and
# buttons (Back and Next now, as it is in the middle); Next from Models 4 of 4 into Nexus and from Nexus into Painting, Back the other way; every
# section's screen opens from wherever the one before left the app; Updates is the last section (no Skip section), Skip all shows on every step but
# the very last, and Done is only there; and Help's line names the new order. The exact words of every step stay in tests/test_v217_tr2b.py.
# TR4 (v222) changed this file: Models now has five steps and Painting four, so the counts read "Models 5 of 5" (four Next presses from the first) and
# "Painting 1 of 4". The checks are as they were.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors, dialogs = [], [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

STATE = """() => { const t = document.getElementById('tour'), ring = t.querySelector('.tour-ring').getBoundingClientRect();
    const el = document.getElementById('headline-card'), r = el.getBoundingClientRect(), px = r.left + r.width / 2, py = r.top + Math.min(10, r.height / 2);
    return { title: document.getElementById('tour-title').textContent, count: document.getElementById('tour-count').textContent,
             buttons: [...t.querySelectorAll('.tour-card button')].filter(b => b.getClientRects().length && !b.closest('.hidden')).map(b => b.textContent),
             shown: Object.keys(views).filter(k => !views[k].classList.contains('hidden')).join(),
             ringOnHeadline: px >= ring.left && px <= ring.right && py >= ring.top && py <= ring.bottom }; }"""
WAIT = "([t, c]) => document.getElementById('tour-title').textContent === t && document.getElementById('tour-count').textContent === c"

def at(page, title, count):
    page.wait_for_function(WAIT, arg=[title, count])
    page.wait_for_timeout(250)
    return page.evaluate(STATE)

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark", reduced_motion="reduce", service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object' && !document.body.classList.contains('ring-loading') && !document.querySelector('.mo-load')")
    page.click("#tour-offer >> text=Start")

    print("\n--- 1. The section order, by Skip section ---")
    titles = []
    for n in range(7):
        page.wait_for_function("() => document.getElementById('tour-title').textContent !== ''")
        page.wait_for_timeout(250)
        titles.append(page.evaluate("() => document.getElementById('tour-title').textContent"))
        if n < 6: page.click("#tour-skip-section")
    check("the sections come in the order Models, Nexus, Painting, Mentor, Shopping, Settings, Updates",
          titles == ["Models", "Nexus", "Painting", "Mentor", "Shopping", "Settings", "Updates"], titles)
    s = page.evaluate(STATE)
    check("Updates is the last section: no Skip section, but Back, Next and Skip all on its first step", s["buttons"] == ["Back", "Next", "Skip all"], s)
    page.click("#tour-next")
    s = at(page, "Updates", "2 of 2")
    check("the very last step (Updates 2 of 2) has only Back and Done (no Skip section, no Skip all)", s["buttons"] == ["Back", "Done"], s)
    page.click("#tour-next")   # Done
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")

    print("\n--- 2. Models into Nexus into Painting, and back ---")
    page.click('.tabs button[data-tab="settings"]')
    page.click('#more-seg button[data-page="help"]')
    page.click("#tour-replay")
    at(page, "Models", "1 of 5")
    for n in range(4): page.click("#tour-next")
    at(page, "Models", "5 of 5")
    page.click("#tour-next")
    s = at(page, "Nexus", "")
    check("Next from Models 5 of 5 goes to Nexus, on the Nexus screen with the progress card ringed, and no count",
          s["shown"] == "dashboard" and s["ringOnHeadline"] and s["count"] == "", s)
    check("Nexus has Back, Next, Skip section and Skip all", s["buttons"] == ["Back", "Next", "Skip section", "Skip all"], s)
    page.click("#tour-next")
    s = at(page, "Painting", "1 of 4")
    check("Next from Nexus goes to Painting 1 of 4, on the Painting screen", s["shown"] == "recipes", s)
    page.click("#tour-back")
    s = at(page, "Nexus", "")
    check("Back from Painting goes to Nexus, on the Nexus screen with the progress card ringed", s["shown"] == "dashboard" and s["ringOnHeadline"], s)
    page.click("#tour-back")
    s = at(page, "Models", "5 of 5")
    check("Back from Nexus goes to Models 5 of 5, on the Models screen", s["shown"] == "units", s)
    page.click("#tour-skip")

    print("\n--- 3. Help names the new order ---")
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    help_text = page.evaluate("() => document.getElementById('view-help').textContent.replace(/\\s+/g, ' ')")
    check("the Show me around line in Help lists Models, Nexus, Painting, Mentor, Shopping, Settings and Updates",
          "Models, Nexus, Painting, Mentor, Shopping, Settings and Updates" in help_text, help_text[:80])

    check("no page errors", not errors, errors)
    check("no browser pop-ups", not dialogs, dialogs)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
