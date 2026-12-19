# TR1 (v207): "Show me around", a six-stop tour. Offered once on a brand-new start only, replayed from Settings > How it works.
# Checks the new behaviour only: the offer (brand-new start only, once only), the six stops in order with their words, the ring and card
# placement, nothing underneath tappable, focus kept in the card, Skip / Done / Back ending on the start circle, the replay button,
# and no change to saved data or the remembered section.
# TR2a (v216) changed this file: the stops are now one-step sections in the order Models, Painting, Mentor, Shopping, Settings, Nexus;
# the card no longer shows "N of 6" (a one-step section shows only its title, and the count is empty); each step's buttons are
# Back (not on the first), Next or Done, Skip section (not in the last section) and Skip all (was Skip; not on the last step);
# and the offer says "About two minutes." (was "About a minute."). The rest of the checks are as TR1 wrote them.
# TR2b (v217) changed this file again: the tour is now 18 steps in seven sections (Models 4, Painting 3, Mentor 2, Shopping 2, Settings 4,
# Updates 2, Nexus 1). Section 1 walks all 18 steps and checks each one's heading and count (STOPS below); the exact words of every step
# are now checked once, in tests/test_v217_tr2b.py, so this file no longer lists them.
# TR4 (v222) changed this file: Models is five steps (a stage-button step is new) and Painting four (Colour is new), so STOPS is 20 steps and the Ask
# Mentor and Shopping step numbers move on by two. The replay with no units (section 3) has no stage step, so its first five steps end on Nexus;
# its checks (ring shown, card clear, no sideways scroll) are as they were.
# TR3 (v219) changed this file: Nexus now comes straight after Models, so STOPS is Models 4, Nexus 1, Painting 3, Mentor 2, Shopping 2, Settings 4,
# Updates 2; Updates is the last section (no Skip section there, and Done only on its second step), and the step numbers for the Ask Mentor
# and Shopping checks move on by one. Section 3 (320 x 568 replay) walks the first five steps.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors, dialogs = [], [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

# (section title, count beside it) for each of the 20 steps, in order. The words are checked in tests/test_v217_tr2b.py.
STOPS = [("Models", "1 of 5"), ("Models", "2 of 5"), ("Models", "3 of 5"), ("Models", "4 of 5"), ("Models", "5 of 5"), ("Nexus", ""), ("Painting", "1 of 4"),
         ("Painting", "2 of 4"), ("Painting", "3 of 4"), ("Painting", "4 of 4"), ("Mentor", "1 of 2"), ("Mentor", "2 of 2"), ("Shopping", "1 of 2"),
         ("Shopping", "2 of 2"), ("Settings", "1 of 4"), ("Settings", "2 of 4"), ("Settings", "3 of 4"), ("Settings", "4 of 4"), ("Updates", "1 of 2"),
         ("Updates", "2 of 2")]
LAST = len(STOPS) - 1

# One look at the open tour: words, buttons, where the ring and card are, what a tap on the ringed area would hit, the section showing.
STATE = """() => {
    const t = document.getElementById('tour'), ring = t.querySelector('.tour-ring').getBoundingClientRect(), card = t.querySelector('.tour-card').getBoundingClientRect();
    const btns = [...t.querySelectorAll('.tour-foot button')].filter(b => b.getClientRects().length);
    const cx = ring.left + ring.width / 2, cy = Math.min(ring.top + ring.height / 2, innerHeight - 2);
    const hit = document.elementFromPoint(cx, cy);
    const shown = Object.keys(views).find(k => !views[k].classList.contains('hidden'));
    return { open: !t.classList.contains('hidden'), title: document.getElementById('tour-title').textContent, line: document.getElementById('tour-line').textContent,
             count: document.getElementById('tour-count').textContent, buttons: btns.map(b => b.textContent),
             small: btns.filter(b => { const r = b.getBoundingClientRect(); return r.width < 44 || r.height < 44; }).length,
             overlap: !(card.bottom <= ring.top || card.top >= ring.bottom || card.right <= ring.left || card.left >= ring.right),
             ringOn: ring.width > 20 && ring.height > 20, hitTour: !!hit && !!hit.closest('#tour'), focusIn: t.contains(document.activeElement),
             sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth, shown, launching: document.body.classList.contains('launching') };
}"""
SAVED = "() => JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))"
RING_DONE = "() => typeof settings === 'object' && !document.body.classList.contains('ring-loading') && !document.querySelector('.mo-load')"

def new_page(b, w=390, h=844, scheme="dark", motion="no-preference"):
    page = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion, service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    return page

def tour_state(page):
    return page.evaluate(STATE)

with sync_playwright() as p:
    b = p.chromium.launch()

    print("\n--- 1. A brand-new start offers the tour once; the 20 steps in order ---")
    page = new_page(b)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    offer = page.evaluate("""() => { const o = document.getElementById('tour-offer'); return o && { title: o.querySelector('h2').textContent, line: o.querySelector('p').textContent,
        buttons: [...o.querySelectorAll('button')].map(b => b.textContent), focus: o.contains(document.activeElement), asked: settings.tourAsked === true,
        onCircle: document.body.classList.contains('launching') }; }""")
    check("the offer shows over the start circle with its words and buttons, Start focused",
          offer == {"title": "Show me around?", "line": "About two minutes.", "buttons": ["Skip", "Start"], "focus": True, "asked": True, "onCircle": True}, offer)
    page.keyboard.press("Tab"); page.keyboard.press("Tab"); page.keyboard.press("Tab")
    check("Tab stays inside the offer", page.evaluate("() => document.getElementById('tour-offer').contains(document.activeElement)"))
    before = page.evaluate(SAVED)
    page.click("#tour-offer >> text=Start")
    seen = []
    for i, (title, count) in enumerate(STOPS):
        page.wait_for_function("([t, c]) => document.getElementById('tour-title').textContent === t && document.getElementById('tour-count').textContent === c", arg=[title, count])
        page.wait_for_timeout(700 if i == 0 else 350)   # the screen and the ring finish moving in
        s = tour_state(page)
        seen.append((s["title"], s["count"]))
        last_of_section = i == LAST or STOPS[i + 1][0] != title
        last_section = title == "Updates"
        ok_buttons = s["buttons"] == (["Back", "Done"] if i == LAST else (["Back"] if i else []) + ["Next"] + ([] if last_section else ["Skip section"]) + ["Skip all"])
        check(f"step {i + 1} ({title} {count}): ring on screen, card clear of it, buttons right, nothing underneath tappable, focus in the card",
              s["ringOn"] and not s["overlap"] and ok_buttons and s["hitTour"] and s["focusIn"] and not s["sideways"] and s["small"] == 0, s)
        if i == 10: check("the Ask Mentor step stays on Nexus and does not open Mentor", s["shown"] == "dashboard" and not page.evaluate("() => !!mentorState"), s)
        if i == 12: check("the Shopping step opens Shopping", s["shown"] == "shopping", s)
        if i < LAST:
            page.keyboard.press("Enter")   # Next has the focus
    check("the 20 steps come in order, each with its section's heading and count", seen == STOPS, seen)
    page.keyboard.press("Tab"); page.keyboard.press("Tab")
    check("Tab goes round the card's Back and Done buttons and back to Done", page.evaluate("() => document.activeElement.id === 'tour-next'"))
    page.click("#tour-next")
    page.wait_for_timeout(300)
    s = tour_state(page)
    check("Done ends the tour on the start circle", not s["open"] and s["launching"], s)
    check("the tour changed nothing saved (units, recipes, paints, settings) and the remembered section is the same",
          page.evaluate(SAVED) == before and page.evaluate("() => settings.tab") == "dashboard")
    page.reload()
    page.wait_for_function(RING_DONE)
    page.wait_for_timeout(300)
    check("asked once only: a reload does not offer it again", page.evaluate("() => !document.getElementById('tour-offer')"))
    page.close()

    print("\n--- 2. Skip on the offer; an existing user is never offered it ---")
    page = new_page(b, 360, 640, "light")
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.click("#tour-offer >> text=Skip")
    check("Skip closes the offer and stays on the start circle, with the circle tappable",
          page.evaluate("() => !document.getElementById('tour-offer') && document.body.classList.contains('launching') && document.getElementById('tour').classList.contains('hidden')"))
    page.reload()
    page.wait_for_function(RING_DONE)
    page.wait_for_timeout(300)
    check("after Skip, a reload does not offer it again", page.evaluate("() => !document.getElementById('tour-offer')"))
    page.close()
    page = new_page(b)
    # someone already using the app (units saved, no tourAsked): the update must not offer it
    page.add_init_script("""(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();
        localStorage.setItem('mini-tracker-models', JSON.stringify([{ id: 1, name: 'Captain', hobby: '40K', faction: 'Ultramarines', stage: 2, count: 1 }]));
        localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'units', examplesChecked: true, recipeExamplesChecked: true }));
        sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();""")
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.wait_for_timeout(400)
    check("an existing user is not offered the tour after the update", page.evaluate("() => !document.getElementById('tour-offer')"))
    page.close()

    print("\n--- 3. Replay from How it works, with renamed stages, no examples and shop links off; Back and Skip end it ---")
    page = new_page(b, 320, 568, "light", "reduce")
    page.add_init_script("""(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();
        localStorage.setItem('mini-tracker-models', '[]');
        localStorage.setItem('shades-of-grey-recipes', JSON.stringify({ recipes: [], paints: [], schemes: [] }));
        localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'help', examplesChecked: true, recipeExamplesChecked: true, hideShops: true,
            stages: ['Bare', 'Built', 'Painting', 'Finished'], doneFrom: 3 }));
        sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();""")
    page.goto("%s#help" % URL)
    page.wait_for_function("() => window.minifolioStarted === true")
    first = page.evaluate("() => { const v = document.getElementById('view-help'), b = v.querySelector('button'); const r = b.getBoundingClientRect(); return [b.id, b.textContent, r.height >= 44, r.width >= 44]; }")
    check("Show me around is the first button on How it works, 44 px or more", first == ["tour-replay", "Show me around", True, True], first)
    before = page.evaluate(SAVED)
    page.click("#tour-replay")
    page.wait_for_function("() => document.getElementById('tour-title').textContent === 'Models'")
    pulse = page.evaluate("() => getComputedStyle(document.querySelector('.tour-ring'), '::after').animationName")
    check("with reduce motion on, the ring does not pulse", pulse == "none", pulse)
    for i in range(5):
        s = tour_state(page)
        check(f"replay step {i + 1} at 320 x 568: ring shown, card clear of it, no sideways scroll", s["ringOn"] and not s["overlap"] and not s["sideways"] and s["small"] == 0, s)
        if i < 4: page.click("#tour-next"); page.wait_for_timeout(250)
    page.go_back()
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    s = tour_state(page)
    check("the phone's Back button ends the tour on the start circle", s["launching"], s)
    check("the replay changed nothing saved and the remembered section is still How it works",
          page.evaluate(SAVED) == before and page.evaluate("() => settings.tab") == "help")
    page.click('.tabs button[data-tab="settings"]')
    page.click('#more-seg button[data-page="help"]')
    page.click("#tour-replay")
    page.wait_for_function("() => document.getElementById('tour-title').textContent === 'Models'")
    page.click("#tour-skip")
    s = tour_state(page)
    check("Skip all ends the tour on the start circle", not s["open"] and s["launching"], s)
    page.close()

    check("no page errors", not errors, errors)
    check("no browser pop-ups", not dialogs, dialogs)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
