"""v90 tests for Minifolio (chunk U5: the Mentor orb in the round button).

New behaviour only:
1. The round Ask Mentor button holds one inline orb graphic (hidden from screen readers, four arcs, a lens), the same button in the bar
   and on the start page, with no image file and no new network request.
2. Size (MD1: quieter): 40 px in the bar, 52 px on the start page; the button keeps its size, its name and its tap area.
3. Colours: every theme, dark and light, paints the arcs and the lens from the theme's own colours (no arc invisible, lens and core differ).
4. The button still opens Ask the Mentor."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t

load, no_sideways = t.load, t.no_sideways
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

THEMES = ["classic", "parchment", "forge", "bench"]   # TH1: Blueprint and Rulebook were removed, so four themes are left

def start(page, w=390, h=844, launch=True):
    page.set_viewport_size({"width": w, "height": h})
    load(page, paints=[], settings={"examplesChecked": True}, launch=launch)

def size(page, sel):
    return page.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }", sel)

# U6b (v126): the orb is now James's Futuristic look (the app icon's ring): five ring segments (ml-k0 to ml-k4 in .ml-segs), the dark lens disc
# (ml-lens) and the centre dot (ml-dot), instead of the old four arcs (orb-a, orb-b, orb-c, orb-dim), lens and core. The checks below follow it.
# U7 (round 7, James's drawings): the Futuristic look keeps the five ring segments, but the lens disc and centre dot became a machined housing
# outlined in the lens colour (every ml-sil outline) round a lit eye (ml-h-eye1). The checks follow what they stand for: an outline and a lit centre.
PAINT_OF = """() => {
    const c = s => getComputedStyle(document.querySelector('#mentor-button ' + s));
    return { segs: [0, 1, 2, 3, 4].map(i => c('.ml-segs .ml-k' + i).stroke), lens: c('.ml-sil').stroke, core: c('.ml-h-eye1').fill };
}"""

def main():
    errors, requests = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("request", lambda r: requests.append(r.url))

        print("\n--- 1. The orb is in the button ---")
        start(page)
        orb = page.locator("#mentor-button svg")
        check("one inline graphic in the button, hidden from screen readers", orb.count() == 1 and orb.get_attribute("aria-hidden") == "true")
        check("five ring segments, an outline and a lit centre (U6b, U7: the Futuristic look)", page.locator("#mentor-button svg .ml-segs circle").count() == 5
              and page.locator("#mentor-button svg .ml-sil").count() >= 1 and page.locator("#mentor-button svg .ml-h-eye1").count() == 1)
        check("no image, no link to a file inside it", page.locator("#mentor-button img, #mentor-button image, #mentor-button use").count() == 0)
        check("the button keeps its name and is still the one component in the bar",
              page.get_attribute("#mentor-button", "aria-label") == "Ask Mentor" and page.locator(".tabs .arc #mentor-button").count() == 1)
        check("no picture or graphic file was fetched", not [u for u in requests if u.split("?")[0].endswith((".svg", ".png", ".jpg", ".webp"))
              and "icon" not in u and "manifest" not in u], requests)
        check("nothing was fetched from another site for it", all(u.startswith(t.BASE) or u.startswith("data:") or u.startswith("blob:") for u in requests if "goatcounter" not in u), requests)

        print("\n--- 2. Size ---")
        check("start page: button 100 px, orb 52 px", size(page, "#mentor-button") == [100, 100] and size(page, "#mentor-button svg") == [52, 52],
              (size(page, "#mentor-button"), size(page, "#mentor-button svg")))
        check("the orb has no resting scale on it", page.evaluate("() => getComputedStyle(document.querySelector('#mentor-button svg')).transform") == "none"
              and page.evaluate("() => getComputedStyle(document.querySelector('#mentor-button')).transform") == "none")
        start(page, launch=False)
        check("in the bar: button 80 px (a tap area over 44 px), orb 40 px", size(page, "#mentor-button") == [80, 80] and size(page, "#mentor-button svg") == [40, 40],
              (size(page, "#mentor-button"), size(page, "#mentor-button svg")))
        label = page.evaluate("() => { const b = document.querySelector('#mentor-button').getBoundingClientRect(), s = document.querySelector('#mentor-button svg').getBoundingClientRect();"
                              " return [s.top >= b.top, s.bottom <= b.bottom - 14]; }")
        check("the orb and the label fit inside the round button", label == [True, True], label)
        for w in (390, 360):
            start(page, w, 780, launch=False)
            check(f"{w} px wide: no sideways scroll, button still 44 px or more", no_sideways(page) and min(size(page, "#mentor-button")) >= 44)

        print("\n--- 3. Colours in every theme ---")
        start(page, launch=False)
        for theme in THEMES:
            for mode in ("dark", "light"):
                page.evaluate("([t, m]) => { const r = document.documentElement; r.dataset.t = t; r.dataset.m = m;"
                              " if (m === 'light') r.dataset.appearance = 'light'; else delete r.dataset.appearance; }", [theme, mode])
                c = page.evaluate(PAINT_OF)
                bar = page.evaluate("() => getComputedStyle(document.querySelector('#mentor-button')).backgroundColor")
                arcs = set(c["segs"])
                ok = (len(arcs) == 5 and all(v not in ("none", "") for v in arcs) and c["lens"] != c["core"] and c["lens"] != bar and c["lens"] != "rgba(0, 0, 0, 0)")
                check(f"{theme} {mode}: five different segments, lens differs from its dot, disc differs from the button", ok, (c, bar))

        print("\n--- 4. It still opens Ask the Mentor ---")
        start(page)
        page.click("#mentor-button")
        page.click(".mentor-suggest"); page.click(".mentor-row >> nth=0")   # MW2 (v129): Paint Picker is the first row inside the Suggestions pill (was a chip). X5: the orb opens the Mentor window; its Paint Picker chip opens the picker in Painting > Colour Lab
        page.wait_for_selector("#cmp-lab-picker")
        # X1: the picker in Painting > Colour Lab
        check("tapping the orb opens the Picker in Colour Lab", page.get_attribute('#lab-seg [data-lab="picker"]', "aria-selected") == "true")

        check("no page errors", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1

if __name__ == "__main__":
    sys.exit(main())
