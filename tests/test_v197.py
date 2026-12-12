"""GC1 tests for Minifolio: a glow answer that names a colour shows paint cards for that colour's own shades (new behaviour only).
1. The engine: the colour glow questions name the recipe and colour (answer.glow); the no-colour glow questions, a glow with no recipe of its
   own, and the colour pairings do not.
2. The window: three cards in the order Core, Middle, Hottest point (dark to light), each with its role word and no sentence; paints you
   own come first; a pairing answer still shows its reasons and no role words.
3. 320, 360 and 390 px wide, dark and light: no sideways scroll, every button and link 44 px or more, nothing over the Not what I asked? link.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v24 as t
import test_v31 as t31

results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

ASK = """(qs) => qs.map((q) => { const a = MinifolioMentor.mentorAnswer(q, { index: knowledgeIndex(), paints: colourIdeaSuggestPool(), tips: MENTOR_TIPS });
    return { q, kind: a.kind, glow: a.glow || null, picks: (a.picks || []).length }; })"""

# what each reply shows: the cards (role word, paint name, ownership word, swatch lightness, any sentence) and the layout
READ = """() => { const box = [...document.querySelectorAll('.mentor-reply')].pop();
    const light = (c) => { const m = c.match(/\\d+/g).map(Number); return (Math.max(...m) + Math.min(...m)) / 510; };
    const cards = [...box.querySelectorAll('.idea-list > li')].map((li) => ({
        role: (li.querySelector('.idea-role') || {}).textContent || '', name: li.querySelector('.idea-name').childNodes[0].textContent,
        tag: li.querySelector('.idea-tag').textContent, why: ((li.querySelector('.idea-why') || {}).textContent || '').trim(),
        l: light(getComputedStyle(li.querySelector('.swatch')).backgroundColor) }));
    const taps = [...box.querySelectorAll('button, a, summary')].filter((x) => x.getBoundingClientRect().width).map((x) => { const r = x.getBoundingClientRect(); return { h: r.height, w: r.width }; });
    const win = document.querySelector('.mentor-window');
    const lastCard = box.querySelector('.idea-list > li:last-child'), tell = box.querySelector('.mentor-tell');
    const a = lastCard && lastCard.getBoundingClientRect(), b = tell && tell.getBoundingClientRect();
    return { cards, small: taps.filter((x) => x.h < 43.5 || x.w < 43.5).length, sideways: document.documentElement.scrollWidth > innerWidth || win.scrollWidth > win.clientWidth,
             over: !!(a && b && a.bottom > b.top && a.top < b.bottom && a.right > b.left && a.left < b.right), tell: !!tell, lead: box.querySelector('.mentor-lead').textContent }; }"""

def open_it(page):
    page.click("#mentor-button")
    page.wait_for_selector(".mentor-window")
    page.wait_for_function("() => document.querySelector('.mentor-window').getAnimations().every(a => a.playState === 'finished')")

def ask(page, q):
    n = page.locator(".mentor-reply").count()
    page.fill(".mentor-input", q)
    page.keyboard.press("Enter")
    page.wait_for_function("(n) => document.querySelectorAll('.mentor-reply').length > n", arg=n)
    page.locator(".mentor-reply").last.locator(".mentor-lead").wait_for()
    return page.evaluate(READ)

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce", color_scheme="dark")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        t.fresh(page)

        print("\n--- 1. The engine ---")
        COLOUR = {"How can I make orange glow": ("fiery-red-glow", "orange"), "Orange glow": ("fiery-red-glow", "orange"), "how can I make red glow": ("fiery-red-glow", "red"),
                  "green glow effect": ("toxic-green-glow", "green"), "blue glow": ("blue-energy-glow", "blue"), "how can I make orange glwo": ("fiery-red-glow", "orange")}
        NONE = ["glowing eyes", "how do I paint a glow", "purple glow", "gold glow", "what goes with orange", "what colours go with orange armour",
                "what colour for orange glowing eyes"]
        got = {a["q"]: a for a in page.evaluate(ASK, list(COLOUR) + NONE)}
        for q, (key, colour) in COLOUR.items():
            check(f"'{q}' names the {key} recipe and {colour}", got[q]["glow"] == {"key": key, "colour": colour}, got[q])
        for q in NONE:
            check(f"'{q}' has no glow cards", got[q]["glow"] is None, got[q])
        check("a pairing still has its own picks", got["what colours go with orange armour"]["picks"] == 3 and got["what colour for orange glowing eyes"]["picks"] == 3, got["what colours go with orange armour"])

        print("\n--- 2. The window ---")
        open_it(page)
        r = ask(page, "How can I make orange glow")
        c = r["cards"]
        check("three cards: Core, Middle, Hottest point", [x["role"] for x in c] == ["Core", "Middle", "Hottest point"], c)
        check("dark to light, a different paint on each", c[0]["l"] < c[1]["l"] < c[2]["l"] and len({x["name"] for x in c}) == 3, c)
        check("no sentence on any card", all(x["why"] == "" for x in c), c)
        check("the recipe's own lead comes first", "orange" in r["lead"].lower(), r["lead"])
        for q in ["glowing eyes", "how do I paint a glow"]:
            check(f"'{q}': no cards", ask(page, q)["cards"] == [], q)
        r = ask(page, "what colours go with orange armour")
        check("a colour pairing keeps its reasons and has no role words", len(r["cards"]) == 3 and all(x["why"] and not x["role"] for x in r["cards"]), r["cards"])

        print("\n--- 2b. Paints you own come first ---")
        mine = [{"id": 1, "brand": "Test", "name": "Own Ember", "colour": "#8e1b1f", "status": "owned"},
                {"id": 2, "brand": "Test", "name": "Own Flame", "colour": "#ef5a24", "status": "owned"},
                {"id": 3, "brand": "Test", "name": "Own Spark", "colour": "#ffd23f", "status": "owned"}]
        t31.load(page, paints=mine)
        open_it(page)
        c = ask(page, "How can I make orange glow")["cards"]
        check("the paints you own are the cards, in order", [x["name"] for x in c] == ["Own Ember", "Own Flame", "Own Spark"], c)
        check("each says you own it", all(x["tag"] == "You own this" for x in c), c)

        print("\n--- 3. Phone widths, dark and light ---")
        browser.close()
        for width, height in [(320, 640), (360, 640), (390, 844)]:
            b = p.chromium.launch()
            pg = b.new_context(viewport={"width": width, "height": height}, service_workers="block", reduced_motion="reduce", color_scheme="dark").new_page()
            pg.on("pageerror", lambda x: errors.append(str(x)))
            t.fresh(pg)
            open_it(pg)
            for scheme in ["dark", "light"]:
                pg.emulate_media(color_scheme=scheme, reduced_motion="reduce")
                r = ask(pg, "How can I make orange glow")
                check(f"{width} px, {scheme}: three cards, no sideways scroll, every button and link 44 px or more",
                      len(r["cards"]) == 3 and not r["sideways"] and r["small"] == 0, r)
                check(f"{width} px, {scheme}: the Not what I asked? link is there and nothing is over it", r["tell"] and not r["over"], r)
            b.close()
        check("no page errors", not errors, errors)

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

main()
