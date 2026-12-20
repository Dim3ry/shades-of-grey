# MD1: Settings > Show Mentor (on by default), and the quieter round Mentor button.
# New behaviour only: the switch hides and restores the button, the window, Mentor's own links, the Mentor look part, the Mentor-only Help lines and the
# Mentor stops in the guided tour (counters still right); old saved settings load with Mentor on; the saved value; the quieter size and a 44 px tap area at
# 320, 360 and 390 px, light and dark; Guides in Painting untouched. Version, files and wording of the Updates entry live in test_version_plumbing.py.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

def seed(settings):
    return ("(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();"
            "localStorage.setItem('mini-tracker-models', JSON.stringify([{ id: 1, name: 'Captain', hobby: '40K', faction: 'Ultramarines', stage: 2, count: 1 }]));"
            "localStorage.setItem('shades-of-grey-settings', JSON.stringify(%s)); sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();" % json.dumps(settings))
BASE = {"tab": "dashboard", "examplesChecked": True, "recipeExamplesChecked": True, "tourAsked": True}

def new_page(b, w=390, h=844, scheme="dark", settings=BASE, bar=True):
    page = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion="reduce", service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.add_init_script(seed(settings))
    page.goto(URL)
    page.wait_for_function("() => window.minifolioStarted === true && !document.querySelector('.mo-load')")
    if bar:   # the start circle is showing on a fresh open: go into the app so the round button is the one in the bottom bar
        page.evaluate("() => document.querySelector('.tabs [data-tab=\"dashboard\"]').click()")
        page.wait_for_function("() => !document.body.classList.contains('launching') && !document.body.classList.contains('mo-travelling')")
        page.wait_for_timeout(150)
    return page

# What a person gets from the round button: can it be seen, tapped, reached; its size and whether it sits inside the screen.
ORB = """() => { const e = document.getElementById('mentor-button'), r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  const mid = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return { vis: cs.visibility, pe: cs.pointerEvents, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, onScreen: r.left >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 1,
           hit: !!mid && (mid === e || e.contains(mid)), side: document.documentElement.scrollWidth > document.documentElement.clientWidth, attr: document.documentElement.dataset.mentor || '' }; }"""
STORED = "() => JSON.parse(localStorage.getItem('shades-of-grey-settings') || '{}')"
def goto_settings(page):
    page.evaluate("() => showTab('settings')")
    page.wait_for_selector("#show-mentor", state="attached")
def flip(page):
    page.evaluate("() => document.getElementById('show-mentor').click()")   # the same change a tap makes (it may sit behind a fold)

with sync_playwright() as p:
    b = p.chromium.launch()

    print("\n--- 1. old saved settings: Mentor on; the button is quieter ---")
    page = new_page(b)
    o = page.evaluate(ORB)
    check("saved settings with no Mentor key load with Mentor on: button visible, tappable, no off marker", o["vis"] == "visible" and o["pe"] != "none" and o["hit"] and o["attr"] == "", o)
    check("the button is 80 px across in the bar (was 100)", o["w"] == 80 and o["h"] == 80, o)
    goto_settings(page)
    check("the Show Mentor switch is ticked and the three looks show", page.evaluate("() => document.getElementById('show-mentor').checked && !document.getElementById('mentor-look-chips').hidden"))
    page.evaluate("() => document.getElementById('mentor-button').click()")
    page.wait_for_selector(".mentor-window")
    page.evaluate("() => document.querySelector('.mentor-input').value = 'how do I paint black armour'")
    page.evaluate("() => document.querySelector('.mentor-form').requestSubmit()")
    page.wait_for_selector(".mentor-tell", state="attached")
    check("with Mentor on, an answer has its 'Not what I asked?' link", page.evaluate("() => document.querySelectorAll('.mentor-tell').length") >= 1)

    print("\n--- 2. switching off hides every Mentor thing, and the window closes ---")
    flip(page)
    page.wait_for_function("() => !document.querySelector('.mentor-window')")
    check("the open Mentor window closed and its Tell us / Not what I asked? links went with it", page.evaluate("() => document.querySelectorAll('.mentor-tell, .mentor-backdrop').length") == 0)
    o = page.evaluate(ORB)
    check("the button is hidden, cannot be tapped and sits behind nothing the person could hit", o["vis"] == "hidden" and o["pe"] == "none" and o["attr"] == "off", o)
    check("the saved setting is hideMentor true, and nothing else changed", page.evaluate(STORED).get("hideMentor") is True and page.evaluate("() => settings.stages.length") > 0)
    check("the three Mentor looks are hidden (the switch stays, to turn it back on)", page.evaluate("() => document.getElementById('mentor-look-chips').hidden && !document.getElementById('show-mentor').hidden && getComputedStyle(document.getElementById('show-mentor')).display !== 'none'"))
    page.evaluate("() => showTab('help')")
    helps = page.evaluate("() => ['help-mentor'].map(id => getComputedStyle(document.getElementById(id)).display).concat([...document.querySelectorAll('#view-help .mentor-only')].map(e => getComputedStyle(e).display))")
    check("the Help lines that are only about Mentor are hidden (at least four)", len(helps) >= 4 and all(h == "none" for h in helps), helps)
    check("the Help line about the bar no longer mentions the round Mentor button", "Ask Mentor" not in page.evaluate("() => document.getElementById('help-tabs').innerText"))
    page.evaluate("() => showTab('recipes')")
    page.evaluate("() => document.querySelector('#recipe-seg button[data-view=\"guides\"]').click()")
    check("Guides in Painting still opens, with its entries, with Mentor off", page.evaluate("() => document.querySelectorAll('#view-recipes .guide-row, #view-recipes [data-guide-key], #view-recipes .guides-list > *').length") > 0
          or page.evaluate("() => !!document.querySelector('#recipe-seg button[data-view=\"guides\"][aria-selected=\"true\"], #recipe-seg button[data-view=\"guides\"][aria-pressed=\"true\"]')"))

    print("\n--- 3. kept after a reload (no flash), and switching on brings it all back with no reload ---")
    page.reload()
    page.wait_for_function("() => window.minifolioStarted === true")
    check("after a reload the page is marked off at once, and the button is still hidden", page.evaluate(ORB)["attr"] == "off" and page.evaluate(ORB)["vis"] == "hidden")
    goto_settings(page)
    check("the switch is unticked", page.evaluate("() => !document.getElementById('show-mentor').checked"))
    flip(page)
    o = page.evaluate(ORB)
    check("on again: the button is back, tappable and unmarked, with no reload", o["vis"] == "visible" and o["pe"] != "none" and o["hit"] and o["attr"] == "", o)
    check("on again: the three looks and the Help lines are back, and the saved key is gone",
          page.evaluate("() => !document.getElementById('mentor-look-chips').hidden && getComputedStyle(document.getElementById('help-mentor')).display !== 'none'") and "hideMentor" not in page.evaluate(STORED))
    page.evaluate("() => document.getElementById('mentor-button').click()")
    page.wait_for_selector(".mentor-window")
    check("on again: Mentor opens and works", page.evaluate("() => !!document.querySelector('.mentor-input')"))
    page.close()

    print("\n--- 4. a junk saved value counts as on ---")
    page = new_page(b, settings=dict(BASE, hideMentor="yes"))
    check("hideMentor 'yes' is dropped and Mentor stays on", page.evaluate(ORB)["vis"] == "visible" and "hideMentor" not in page.evaluate(STORED))
    page.close()

    print("\n--- 5. the guided tour ---")
    def tour_walk(page):
        page.evaluate("() => showTab('help')")
        page.click("#tour-replay")
        out = []
        for i in range(30):
            page.wait_for_function("(n) => document.getElementById('tour-line').textContent !== n", arg="\u0000" if i == 0 else out[-1]["line"])
            page.wait_for_timeout(60)
            s = page.evaluate("() => ({ title: document.getElementById('tour-title').textContent, count: document.getElementById('tour-count').textContent, line: document.getElementById('tour-line').textContent,"
                              " skip: !document.getElementById('tour-skip-section').classList.contains('hidden'), next: document.getElementById('tour-next').textContent })")
            out.append(s)
            if s["next"] == "Done": break
            page.click("#tour-next")
        return out
    page = new_page(b)
    on = tour_walk(page)
    mentor_lines = {"Ask a painting question from any screen.", "Mentor answers basic painting questions from the Guides, and can help you find your way around the app.", "Change how Mentor looks."}
    check("Mentor on: the tour has a Mentor section (two steps) and the look step in Settings", [s["title"] for s in on].count("Mentor") == 2 and mentor_lines <= {s["line"] for s in on}, [s["title"] for s in on])
    page.close()
    page = new_page(b, settings=dict(BASE, hideMentor=True))
    off = tour_walk(page)
    titles = [s["title"] for s in off]
    check("Mentor off: the same tour minus exactly the three Mentor steps, in the same order", [s["line"] for s in off] == [s["line"] for s in on if s["line"] not in mentor_lines], [s["line"] for s in off])
    check("Mentor off: no Mentor section, no Mentor picture step, no step about Mentor looks", "Mentor" not in titles and not any("Mentor" in s["line"] for s in off), titles)
    def counts_ok(walk):   # each section reads 'k of N' with N the steps shown in it, and no counter when it has one step
        for t in dict.fromkeys(s["title"] for s in walk):
            sec = [s for s in walk if s["title"] == t]
            want = [("%d of %d" % (i + 1, len(sec))) if len(sec) > 1 else "" for i in range(len(sec))]
            if [s["count"] for s in sec] != want: return False
        return True
    check("Mentor off: every section's counter reads right (Settings now 1 to 3 of 3)", counts_ok(off) and [s["count"] for s in off if s["title"] == "Settings"] == ["1 of 3", "2 of 3", "3 of 3"], [(s["title"], s["count"]) for s in off])
    check("Mentor on: every section's counter reads right too", counts_ok(on))
    last_title = off[-1]["title"]
    check("Mentor off: Skip section shows everywhere except the last section", all(s["skip"] == (s["title"] != last_title) for s in off), [(s["title"], s["skip"]) for s in off])
    page.close()
    page = new_page(b, settings=dict(BASE, hideMentor=True))
    page.evaluate("() => showTab('help')"); page.click("#tour-replay"); page.wait_for_selector("#tour:not(.hidden)")
    seen = []
    for _ in range(len(dict.fromkeys(titles)) - 1):
        page.wait_for_timeout(120); seen.append(page.evaluate("() => document.getElementById('tour-title').textContent")); page.click("#tour-skip-section")
    page.wait_for_timeout(120); seen.append(page.evaluate("() => document.getElementById('tour-title').textContent"))
    check("Mentor off: Skip section moves through the sections shown, one at a time (never Mentor)", seen == list(dict.fromkeys(titles)), seen)
    page.close()

    print("\n--- 6. sizes: 320, 360 and 390 px wide, light and dark ---")
    for w in (320, 360, 390):
        for scheme in ("dark", "light"):
            page = new_page(b, w=w, h=700, scheme=scheme)
            o = page.evaluate(ORB)
            check("%d px %s, on: button inside the screen, tap area 44 px or more, no sideways scroll" % (w, scheme), o["onScreen"] and o["w"] >= 44 and o["h"] >= 44 and not o["side"] and o["hit"], o)
            page.evaluate("() => { settings.hideMentor = true; saveSettings(); applyMentorShown(); }")
            o = page.evaluate(ORB)
            bar = page.evaluate("() => [...document.querySelectorAll('.tabs [data-tab]')].map(e => { const r = e.getBoundingClientRect(); return r.width >= 44 && r.height >= 44 && getComputedStyle(e).visibility === 'visible'; })")
            check("%d px %s, off: button hidden, the four bar sections stay, no sideways scroll" % (w, scheme), o["vis"] == "hidden" and not o["side"] and len(bar) == 4 and all(bar), (o, bar))
            page.close()
    page = new_page(b, w=390, h=844, bar=False)
    o = page.evaluate(ORB)
    check("a fresh open shows the start circle", page.evaluate("() => document.body.classList.contains('launching')"))
    check("on the start circle the button is 100 px (was 124), inside the screen", o["w"] == 100 and o["onScreen"] and not o["side"], o)
    page.close()

    check("no page errors in any of it", not errors, errors[:3])
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
