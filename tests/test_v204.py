"""PE2 (v204): the photo editor's Select tool. A tap adds the connected area of similar colour to the same mask the brush uses.
Checks, with made-up pictures: a tap selects the background and not the model; only connected areas are selected (a same-colour area
behind a wall is not); a gradient background takes two taps; a model of nearly the same colour leaks and the Rubber fixes it; a wider
Range never selects less (and the slider redoes the last tap as ONE Undo step); the worst case (1200 by 1200, one colour) is quick;
taps outside the picture do nothing; Undo takes back one tap; Select works with Black out and with Blur; the selected edge is soft by
only a pixel or two; the screen fits at 390 and 360 px, dark and light.
The editor is opened directly (PhotoEditor.open), because how photos reach it is tested in test_v201.py and test_v202.py.
Set SOG_SHOTS to a folder to also save screenshots there (nothing is written otherwise)."""
import os
from playwright.sync_api import sync_playwright
from launch_helpers import app_ready, leave_launch

PORT = os.environ.get("SOG_PORT", "8765")
URL = f"http://localhost:{PORT}/index.html"
SHOTS = os.environ.get("SOG_SHOTS")
results, errors = [], []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

STAGES = ["Unassembled", "Part assembled", "Assembled", "Primed", "Part painted", "Tabletop ready", "Needs touch-ups", "Display ready"]

def seed(page, appearance="dark"):
    page.goto(URL)
    page.evaluate("""(s) => { localStorage.clear(); localStorage.setItem('shades-of-grey-settings', JSON.stringify(s)); }""",
                  {"palette": "ice", "tab": "units", "stages": STAGES, "doneFrom": 5, "examplesChecked": True, "appearance": appearance})
    page.reload()
    app_ready(page)
    leave_launch(page)

# The pictures, made inside the page (a little deterministic noise on every colour, like a real photo).
#  plain:    pale blue-grey wall (180,200,210), a brown-red model in the middle, and a brown-red wall near the right edge that cuts off a strip
#            of wall colour (x from .86): the strip is the same colour as the wall but not joined to it.
#  gradient: a wall that goes from light (left) to dark (right), the same model.
#  leak:     a grey wall and a model that is almost the same grey.
#  bands:    five bands of grey, each a little darker than the one before (about 8, 15, 23 and 31 colour steps from the first).
#  flat:     1200 by 1200 of one colour.
MAKE = """(kind) => new Promise(resolve => {
    const big = kind === 'flat';
    const w = big ? 1200 : 800, h = big ? 1200 : 600, c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d'), d = x.createImageData(w, h); let s = 777;
    const rnd = (n) => { s = (s * 1103515245 + 12345) & 0x7fffffff; return ((s >> 5) % (2 * n + 1)) - n; };
    const BANDS = [150, 128, 110, 91, 72];
    for (let i = 0; i < w * h; i++) {
        const px = i % w, py = (i - px) / w, fx = px / w, fy = py / h; let r, g, b, n = 6;
        if (kind === 'plain') {
            [r, g, b] = [180, 200, 210];
            if (fx >= .35 && fx < .65 && fy >= .3 && fy < .8) [r, g, b] = [120, 60, 40];
            if (fx >= .84 && fx < .86) [r, g, b] = [120, 60, 40];
        } else if (kind === 'gradient') {
            const t = fx; [r, g, b] = [210 - 140 * t, 215 - 140 * t, 225 - 140 * t];
            if (fx >= .4 && fx < .6 && fy >= .3 && fy < .8) [r, g, b] = [120, 60, 40];
        } else if (kind === 'leak') {
            n = 3; [r, g, b] = [150, 150, 150];
            if (fx >= .4 && fx < .6 && fy >= .35 && fy < .65) [r, g, b] = [160, 158, 152];
        } else if (kind === 'bands') {
            n = 0; r = g = b = BANDS[Math.min(4, Math.floor(fx * 5))];
        } else { n = 0; [r, g, b] = [120, 140, 160]; }
        const j = i * 4;
        d.data[j] = Math.max(0, Math.min(255, r + (n ? rnd(n) : 0))); d.data[j + 1] = Math.max(0, Math.min(255, g + (n ? rnd(n) : 0)));
        d.data[j + 2] = Math.max(0, Math.min(255, b + (n ? rnd(n) : 0))); d.data[j + 3] = 255;
    }
    x.putImageData(d, 0, 0);
    c.toBlob(resolve, 'image/png');
})"""

def open_editor(page, kind):
    blob = page.evaluate_handle(MAKE, kind)
    page.evaluate("(b) => { window.__res = null; PhotoEditor.open({ blob: b }).then(r => { window.__res = r; }); }", blob)
    page.wait_for_selector(".pe .pe-canvas", state="visible", timeout=8000)
    page.wait_for_timeout(250)

def at(page, fx, fy):
    b = page.evaluate("() => { const r = document.querySelector('.pe-canvas').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    return b[0] + b[2] * fx, b[1] + b[3] * fy

def tap(page, fx, fy):
    x, y = at(page, fx, fy)
    page.mouse.click(x, y)

def drag(page, a, b, steps=14):
    x0, y0 = at(page, *a); x1, y1 = at(page, *b)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move(x1, y1, steps=steps); page.mouse.up()

def click(page, label):
    page.click(f'.pe button:has-text("{label}")')

def state(page):
    return page.evaluate("PhotoEditor._state()")

def px(page, fx, fy):
    """The colour [r, g, b] the screen picture shows at a place (fx, fy are 0 to 1 across the picture)."""
    return page.evaluate("""([fx, fy]) => { const c = document.querySelector('.pe-canvas'); return Array.from(c.getContext('2d').getImageData(Math.floor(fx * c.width), Math.floor(fy * c.height), 1, 1).data).slice(0, 3); }""", [fx, fy])

def is_black(p):
    return sum(p) < 40

def set_range(page, value):
    """Move the Range slider the way a finger does, and wait until the picture has been redone."""
    n = state(page)["selectRuns"]
    page.fill(".pe .pe-range", str(value))
    page.wait_for_function("(n) => PhotoEditor._state().selectRuns > n", arg=n, timeout=5000)

def fingerprint(page):
    return page.evaluate("""() => { const c = document.querySelector('.pe-canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let h = 2166136261; for (let i = 0; i < d.length; i += 4) { h = Math.imul(h ^ d[i], 16777619) ^ d[i + 1]; h = Math.imul(h, 16777619) ^ d[i + 2]; } return h >>> 0; }""")

def save_region(page, name, box):
    page.evaluate("""([name, box]) => { const c = document.querySelector('.pe-canvas'); const x0 = Math.floor(box[0] * c.width), y0 = Math.floor(box[1] * c.height), x1 = Math.floor(box[2] * c.width), y1 = Math.floor(box[3] * c.height);
        window[name] = Array.from(c.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data); }""", [name, box])

def region_equal(page, name, box):
    return page.evaluate("""([name, box]) => { const c = document.querySelector('.pe-canvas'); const x0 = Math.floor(box[0] * c.width), y0 = Math.floor(box[1] * c.height), x1 = Math.floor(box[2] * c.width), y1 = Math.floor(box[3] * c.height);
        const d = c.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data, a = window[name]; if (!a || a.length !== d.length) return false; for (let i = 0; i < d.length; i++) if (d[i] !== a[i]) return false; return true; }""", [name, box])

def close_editor(page):
    click(page, "Skip")
    page.wait_for_function("() => window.__res !== null", timeout=5000)
    page.wait_for_timeout(100)

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("dialog", lambda d: (errors.append("dialog: " + d.message), d.dismiss()))
        seed(page)

        print("\n--- 1. The tool chips and the Range slider ---")
        open_editor(page, "plain")
        chips = page.evaluate("""() => [...document.querySelectorAll('.pe [aria-label="Tool"] button')].map(b => { const r = b.getBoundingClientRect(); return { t: b.textContent, on: b.getAttribute('aria-pressed'), w: r.width, h: r.height }; })""")
        check("the Tool group is Brush, Select, Rubber, with Brush on, all 44 px or more", [c["t"] for c in chips] == ["Brush", "Select", "Rubber"] and chips[0]["on"] == "true" and all(c["w"] >= 44 and c["h"] >= 44 for c in chips), chips)
        vis = lambda sel: page.evaluate("(s) => { const e = document.querySelector(s); return !!e && e.getBoundingClientRect().height > 0; }", sel)
        check("with Brush the brush sizes show and the Range slider does not", vis(".pe [aria-label='Brush size']") and not vis(".pe .pe-range"))
        click(page, "Select")
        rng = page.evaluate("""() => { const i = document.querySelector('.pe .pe-range'); const r = i.getBoundingClientRect(); return { v: i.value, min: i.min, max: i.max, h: r.height }; }""")
        check("with Select the Range slider shows (0 to 100, starting in the middle, 44 px tall) in place of the brush sizes",
              vis(".pe .pe-range") and not vis(".pe [aria-label='Brush size']") and rng["v"] == "50" and rng["min"] == "0" and rng["max"] == "100" and rng["h"] >= 44, rng)

        print("\n--- 2. A tap selects the background, not the model, and only what is joined to it ---")
        tap(page, .1, .1)
        check("the tapped wall goes black (Black out), including far from the tap", is_black(px(page, .1, .1)) and is_black(px(page, .2, .9)) and is_black(px(page, .75, .1)))
        check("the model is not selected", px(page, .5, .5) != [0, 0, 0] and px(page, .5, .5)[0] > 100 and px(page, .36, .35)[0] > 100)
        check("the strip behind the wall is the same colour but not joined, so it is not selected", px(page, .95, .5)[2] > 150 and px(page, .93, .1)[2] > 150, px(page, .95, .5))
        check("one tap is one Undo step", state(page)["undoSteps"] == 1, state(page))
        # the edge: along a row, how many pixels are only partly selected? (model is (120,60,40): green 60; selected is black: green 0)
        edge = page.evaluate("""() => { const c = document.querySelector('.pe-canvas'); const y = Math.floor(c.height * .5); const d = c.getContext('2d').getImageData(0, y, c.width, 1).data;
            let part = 0, first = -1; for (let x = Math.floor(c.width * .3); x < Math.floor(c.width * .4); x++) { const g = d[x * 4 + 1]; if (g > 8 && g < 52) part++; if (first < 0 && g >= 30) first = x; }
            return { part, first, want: Math.round(c.width * .35) }; }""")
        check("the edge of the selection is soft by only 1 to 3 pixels, and sits where the model begins (within 4 px)", 1 <= edge["part"] <= 3 and abs(edge["first"] - edge["want"]) <= 4, edge)
        click(page, "Reset")
        check("Reset clears the selection", is_black(px(page, .1, .1)) is False and state(page)["painted"] == 0 and state(page)["undoSteps"] == 2)
        click(page, "Undo")
        check("and Reset can be undone", is_black(px(page, .1, .1)) and not is_black(px(page, .5, .5)))
        close_editor(page)

        print("\n--- 3. A background that goes from light to dark ---")
        open_editor(page, "gradient")
        click(page, "Select")
        tap(page, .05, .1)
        check("one tap on the light end selects the light part, not the dark end, not the model",
              is_black(px(page, .2, .1)) and not is_black(px(page, .8, .1)) and not is_black(px(page, .5, .5)))
        tap(page, .95, .1)
        check("a second tap on the dark end adds that part; the model is still left alone",
              is_black(px(page, .2, .1)) and is_black(px(page, .8, .1)) and not is_black(px(page, .5, .5)))
        check("two taps are two Undo steps", state(page)["undoSteps"] == 2)
        close_editor(page)

        print("\n--- 4. Range: wider never selects less; the slider redoes the last tap as one Undo step ---")
        open_editor(page, "bands")
        click(page, "Select")
        tap(page, .05, .5)   # the lightest band; each band to the right is darker
        counts, bands_on = [], []
        for v in (0, 25, 50, 75, 100):
            if v != 50: set_range(page, v)
            counts.append(state(page)["painted"])
            bands_on.append([i for i, fx in enumerate((.1, .3, .5, .7, .9)) if is_black(px(page, fx, .5))])
        check("painted area never gets smaller as Range goes from narrow to wide", all(a <= b for a, b in zip(counts, counts[1:])) and counts[0] < counts[-1], counts)
        check("each wider Range keeps every band the narrower one had", all(set(a) <= set(b) for a, b in zip(bands_on, bands_on[1:])), bands_on)
        check("narrow Range takes only the tapped band; wide takes all five; the middle takes some of the others", bands_on[0] == [0] and bands_on[-1] == [0, 1, 2, 3, 4] and 1 < len(bands_on[2]) < 5, bands_on)
        check("moving the slider many times is still ONE Undo step", state(page)["undoSteps"] == 1, state(page))
        set_range(page, 20)
        click(page, "Undo")
        check("Undo takes the whole tap away, whatever Range it ended on", state(page)["painted"] == 0 and not is_black(px(page, .1, .5)))
        close_editor(page)

        print("\n--- 5. A model nearly the colour of the wall leaks; the Rubber fixes it ---")
        open_editor(page, "leak")
        click(page, "Select")
        tap(page, .1, .1)
        check("with the default Range the selection leaks into the model (known hard case)", is_black(px(page, .5, .5)) and is_black(px(page, .1, .1)))
        click(page, "Rubber"); click(page, "Large")
        for y in (.42, .5, .58): drag(page, (.38, y), (.62, y))
        check("the Rubber puts the model back, and the wall stays black", px(page, .5, .5)[0] > 100 and px(page, .45, .45)[0] > 100 and is_black(px(page, .1, .1)) and is_black(px(page, .85, .5)), px(page, .5, .5))
        for _ in range(3): click(page, "Undo")
        check("Undo of the three rubber strokes brings the leak back", is_black(px(page, .5, .5)))
        close_editor(page)

        print("\n--- 6. Speed: the worst case, a 1200 by 1200 picture of one colour ---")
        open_editor(page, "flat")
        click(page, "Select")
        tap(page, .5, .5)
        st = state(page)
        check("the whole picture is selected, and the first tap (small copy included) takes under 150 ms", st["painted"] == 1200 * 1200 and st["tapMs"] < 150, st)
        set_range(page, 90)
        check("redoing it with the slider is under 150 ms too", state(page)["tapMs"] < 150, state(page))
        close_editor(page)

        print("\n--- 7. Taps outside the picture do nothing; taps on the very edge work ---")
        open_editor(page, "plain")
        click(page, "Select")
        page.evaluate("""() => { const c = document.querySelector('.pe-canvas'), r = c.getBoundingClientRect();
            const go = (x, y) => c.dispatchEvent(new PointerEvent('pointerdown', { clientX: x, clientY: y, pointerId: 7, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true }));
            go(r.left - 30, r.top + 40); go(r.right + 30, r.top + 40); go(r.left + 40, r.top - 30); go(r.left + 40, r.bottom + 30); go(r.right, r.bottom); go(r.left + 40, r.top - 0.5); }""")
        check("six taps just outside the picture selected nothing and made no Undo step", state(page)["painted"] == 0 and state(page)["undoSteps"] == 0, state(page))
        page.evaluate("""() => { const c = document.querySelector('.pe-canvas'), r = c.getBoundingClientRect();
            c.dispatchEvent(new PointerEvent('pointerdown', { clientX: r.left + 0.2, clientY: r.top + 0.2, pointerId: 8, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true })); }""")
        check("a tap in the very corner of the picture works", state(page)["painted"] > 100000 and is_black(px(page, .02, .02)), state(page))
        close_editor(page)

        print("\n--- 8. Undo takes back one tap at a time ---")
        open_editor(page, "plain")
        click(page, "Select")
        tap(page, .1, .1)
        one = state(page)["painted"]
        tap(page, .95, .5)   # the strip behind the wall
        two = state(page)["painted"]
        check("the second tap adds the strip behind the wall", two > one and is_black(px(page, .95, .5)))
        click(page, "Undo")
        check("Undo takes back only the second tap", state(page)["painted"] == one and not is_black(px(page, .95, .5)) and is_black(px(page, .1, .1)))
        click(page, "Undo")
        check("Undo again takes back the first", state(page)["painted"] == 0 and not is_black(px(page, .1, .1)))
        close_editor(page)

        print("\n--- 9. Select works with Black out and with Blur ---")
        open_editor(page, "plain")
        save_region(page, "__model", (.4, .35, .6, .75))
        save_region(page, "__wall", (.02, .05, .3, .25))
        click(page, "Select"); tap(page, .1, .1)
        before = fingerprint(page)
        click(page, "Blur")
        wall_now = page.evaluate("""() => { const c = document.querySelector('.pe-canvas'); const d = c.getContext('2d').getImageData(Math.floor(c.width * .02), Math.floor(c.height * .05), Math.floor(c.width * .28), Math.floor(c.height * .2)).data; let dark = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] < 40) dark++; return dark; }""")
        check("under Blur the selected wall is no longer black and not the plain picture", wall_now == 0 and fingerprint(page) != before and not region_equal(page, "__wall", (.02, .05, .3, .25)))
        check("under Blur the model is untouched, pixel for pixel", region_equal(page, "__model", (.4, .35, .6, .75)))
        click(page, "Black out")
        check("back to Black out the very same picture returns", fingerprint(page) == before)
        close_editor(page)

        print("\n--- 10. Done saves the selection; closing lets go of the small copy ---")
        open_editor(page, "plain")
        click(page, "Select"); tap(page, .1, .1)
        click(page, "Done")
        page.wait_for_function("() => window.__res !== null", timeout=8000)
        res = page.evaluate("""async () => { const r = window.__res; if (r.status !== 'edited') return { status: r.status };
            const img = await new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.src = URL.createObjectURL(r.blob); });
            const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
            const at = (fx, fy) => Array.from(x.getImageData(Math.floor(fx * img.width), Math.floor(fy * img.height), 1, 1).data).slice(0, 3);
            return { status: r.status, wall: at(.1, .1), model: at(.5, .5), open: PhotoEditor.isOpen(), state: PhotoEditor._state() }; }""")
        check("Done gives a picture with the wall black and the model kept, and the editor holds nothing afterwards",
              res.get("status") == "edited" and sum(res["wall"]) < 60 and res["model"][0] > 90 and res["open"] is False and res["state"] is None, res)

        print("\n--- 11. Layouts: 390 and 360 px, dark and light ---")
        for width, height in ((390, 844), (360, 640)):
            for appearance in ("dark", "light"):
                ctx2 = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                pg = ctx2.new_page()
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                seed(pg, appearance)
                open_editor(pg, "plain")
                click(pg, "Select"); tap(pg, .1, .1)
                fit = pg.evaluate("""() => { const vw = innerWidth, vh = innerHeight; const els = [...document.querySelectorAll('.pe button'), document.querySelector('.pe .pe-range')];
                    const bad = els.filter(b => b.getBoundingClientRect().height > 0).filter(b => { const r = b.getBoundingClientRect(); return r.width < 44 || r.height < 44 || r.left < 0 || r.right > vw + .5 || r.bottom > vh + .5; }).map(b => b.textContent || b.className);
                    const cv = document.querySelector('.pe-canvas').getBoundingClientRect();
                    return { bad, sideways: document.documentElement.scrollWidth > vw || document.querySelector('.pe').scrollWidth > vw, canvasH: cv.height }; }""")
                check(f"{width} px {appearance}: no sideways scroll, buttons and slider 44 px or more and on screen, the picture still has room", not fit["bad"] and not fit["sideways"] and fit["canvasH"] >= 150, fit)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True)
                    pg.screenshot(path=os.path.join(SHOTS, f"pe2_select_{width}_{appearance}.png"))
                click(pg, "Skip")
                ctx2.close()

        check("no console errors, page errors or pop-ups", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    raise SystemExit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
