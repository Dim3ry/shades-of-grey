"""PE1c (v203): the photo editor gets a second effect, Blur, next to Black out.
Checks, with made-up pictures: Blur changes pixels inside the painted area and leaves the rest alone; switching Black out and Blur redraws
the whole painted area (also strokes painted under the other effect); it works with the canvas "filter" setting removed (as in older iPhone
Safari); a picture of 1-pixel stripes ends up flat under Blur; painted edges do not turn dark; Undo and Rubber work with Blur; Done saves
the blurred picture; closing lets go of every canvas; the screen fits at 390 and 360 px, dark and light.
The editor is opened directly (PhotoEditor.open), because how photos reach it is tested in test_v201.py and test_v202.py.
Set SOG_SHOTS to a folder to also save screenshots there (nothing is written otherwise)."""
import os, re
from playwright.sync_api import sync_playwright
from launch_helpers import app_ready, leave_launch

PORT = os.environ.get("SOG_PORT", "8765")
URL = f"http://localhost:{PORT}/index.html"
SHOTS = os.environ.get("SOG_SHOTS")
HERE = os.path.dirname(os.path.abspath(__file__))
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

# The pictures, made inside the page. "noise" is bright random colour (90 to 230 in every channel), so nothing in it is dark and Blur
# turns it into a flat mid colour. "stripes" is 1-pixel black and white columns. "halves" is red on the left and blue on the right.
MAKE = """(kind) => new Promise(resolve => {
    const w = 400, h = 300, c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d'), d = x.createImageData(w, h); let s = 12345;
    for (let i = 0; i < w * h; i++) {
        const px = i % w; let r, g, b;
        if (kind === 'noise') { s = (s * 1103515245 + 12345) & 0x7fffffff; r = 90 + (s >> 4) % 140; s = (s * 1103515245 + 12345) & 0x7fffffff; g = 90 + (s >> 4) % 140; s = (s * 1103515245 + 12345) & 0x7fffffff; b = 90 + (s >> 4) % 140; }
        else if (kind === 'stripes') { r = g = b = px % 2 ? 255 : 0; }
        else { [r, g, b] = px < w / 2 ? [200, 40, 40] : [40, 40, 200]; }
        d.data[i * 4] = r; d.data[i * 4 + 1] = g; d.data[i * 4 + 2] = b; d.data[i * 4 + 3] = 255;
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

def drag(page, a, b, steps=14):
    x0, y0 = at(page, *a); x1, y1 = at(page, *b)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move(x1, y1, steps=steps); page.mouse.up()

def click(page, label):
    page.click(f'.pe button:has-text("{label}")')

def stats(page, box=None):
    """A fingerprint of what the screen picture shows: a hash of every pixel, how many pixels are dark, the darkest green, and the range of
    brightness inside box (fx0, fy0, fx1, fy1)."""
    return page.evaluate("""(box) => { const c = document.querySelector('.pe-canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let hash = 2166136261, dark = 0, ming = 255;
        for (let i = 0; i < d.length; i += 4) { hash = Math.imul(hash ^ d[i], 16777619) ^ d[i + 1]; hash = Math.imul(hash, 16777619) ^ d[i + 2];
            if (d[i] < 40 && d[i + 1] < 40 && d[i + 2] < 40) dark++; if (d[i + 1] < ming) ming = d[i + 1]; }
        let lo = 255, hi = 0, mean = 0, n = 0;
        if (box) { for (let y = Math.floor(box[1] * c.height); y < Math.floor(box[3] * c.height); y++) for (let x = Math.floor(box[0] * c.width); x < Math.floor(box[2] * c.width); x++) {
            const v = d[(y * c.width + x) * 4]; lo = Math.min(lo, v); hi = Math.max(hi, v); mean += v; n++; } }
        return { hash: hash >>> 0, dark, ming, range: hi - lo, mean: n ? mean / n : 0 }; }""", box)

def region_equal(page, a_name, box):
    """Compare a region of the screen picture with the copy kept in window[a_name] (saved by save_region)."""
    return page.evaluate("""([name, box]) => { const c = document.querySelector('.pe-canvas'); const x0 = Math.floor(box[0] * c.width), y0 = Math.floor(box[1] * c.height), x1 = Math.floor(box[2] * c.width), y1 = Math.floor(box[3] * c.height);
        const d = c.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data, a = window[name]; if (!a || a.length !== d.length) return false; for (let i = 0; i < d.length; i++) if (d[i] !== a[i]) return false; return true; }""", [a_name, box])

def save_region(page, name, box):
    page.evaluate("""([name, box]) => { const c = document.querySelector('.pe-canvas'); const x0 = Math.floor(box[0] * c.width), y0 = Math.floor(box[1] * c.height), x1 = Math.floor(box[2] * c.width), y1 = Math.floor(box[3] * c.height);
        window[name] = Array.from(c.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data); }""", [name, box])

def state(page):
    return page.evaluate("PhotoEditor._state()")

def close_editor(page):
    click(page, "Skip")
    page.wait_for_function("() => window.__res !== null", timeout=5000)
    page.wait_for_timeout(100)

def main():
    src = open(os.path.join(HERE, "..", "photo-editor.js"), encoding="utf-8").read()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        seed(page)

        print("\n--- 1. The effect chips ---")
        open_editor(page, "noise")
        chips = page.evaluate("""() => { const g = document.querySelector('.pe [aria-label="Effect"]'); return g ? [...g.querySelectorAll('button')].map(b => { const r = b.getBoundingClientRect(); return { t: b.textContent, on: b.getAttribute('aria-pressed'), w: r.width, h: r.height }; }) : null; }""")
        check("the Effect group has three chips, Black out, Blur and Colour (PE4 added Colour), with Black out on", chips and [c["t"] for c in chips] == ["Black out", "Blur", "Colour"] and [c["on"] for c in chips] == ["true", "false", "false"], chips)
        check("all three chips are at least 44 px", chips and all(c["w"] >= 44 and c["h"] >= 44 for c in chips), chips)
        check("nothing is built for Blur until it is used", state(page)["effect"] == "blackout" and state(page)["blurBuilt"] is False)

        print("\n--- 2. Blur changes only the painted area; switching redraws all of it ---")
        click(page, "Large")
        before = stats(page)
        save_region(page, "__outside", (0.0, 0.0, 1.0, 0.2))   # a strip the brush never reaches
        drag(page, (.1, .5), (.5, .5))
        black = stats(page)
        check("Black out: the stroke made dark pixels", before["dark"] == 0 and black["dark"] > 1000, (before, black))
        click(page, "Blur")
        blur1 = stats(page)
        check("Blur: the same stroke is no longer dark, and the picture changed", blur1["dark"] == 0 and blur1["hash"] != black["hash"], blur1)
        check("Blur: the Blur chip is on and the effect is Blur", state(page)["effect"] == "blur" and state(page)["blurBuilt"] is True and page.evaluate("document.querySelector('.pe [data-value=blur]').getAttribute('aria-pressed')") == "true")
        check("Blur leaves the pixels outside the painted area exactly as they were", region_equal(page, "__outside", (0.0, 0.0, 1.0, 0.2)))
        mid = stats(page, (.2, .46, .4, .54))
        check("Blur turns bright noise inside the stroke into a flat colour (range 14 or less, original about 140)", mid["range"] <= 14, mid)
        drag(page, (.6, .8), (.9, .8))   # a second stroke, painted while Blur is on
        click(page, "Black out")
        both = stats(page)
        check("back to Black out: both strokes are black, including the one painted under Blur", both["dark"] > black["dark"] + 800, (black, both))
        click(page, "Blur")
        check("and Blur again: nothing is dark and it matches what Blur showed (the first stroke area)", stats(page)["dark"] == 0 and region_equal(page, "__outside", (0.0, 0.0, 1.0, 0.2)))
        click(page, "Black out")
        check("Black out again gives the very same picture as before (a clean redraw)", stats(page)["hash"] == both["hash"])
        close_editor(page)

        print("\n--- 3. Painted edges do not go dark; stripes become flat ---")
        open_editor(page, "halves")
        click(page, "Blur"); click(page, "Large")
        drag(page, (.1, .5), (.9, .5)); drag(page, (.1, .3), (.9, .3))
        s = stats(page)
        check("red and blue picture under Blur: no pixel anywhere gets darker than the picture (green stays 40 or more)", s["ming"] >= 38, s)
        close_editor(page)
        open_editor(page, "stripes")
        click(page, "Blur"); click(page, "Large")
        for y in (.3, .5, .7): drag(page, (.05, y), (.95, y))
        outside = stats(page, (.0, .0, 1.0, .1))
        inside = stats(page, (.3, .45, .7, .55))
        check("a picture of 1-pixel black and white stripes: untouched part still has full contrast", outside["range"] >= 250, outside)
        check("under Blur the stripes are nearly flat (range 8 or less, grey in the middle)", inside["range"] <= 8 and 118 <= inside["mean"] <= 138, inside)
        close_editor(page)

        print("\n--- 4. Undo and Rubber with Blur ---")
        open_editor(page, "noise")
        click(page, "Blur"); click(page, "Large")
        save_region(page, "__plain", (.0, .0, 1.0, 1.0))
        save_region(page, "__mid", (.3, .47, .7, .53))
        drag(page, (.2, .5), (.8, .5))
        painted = stats(page, (.3, .47, .7, .53))
        check("a Blur stroke flattens its area", painted["range"] <= 14, painted)
        click(page, "Undo")
        check("Undo takes the blur away: the picture is exactly the original again", region_equal(page, "__plain", (.0, .0, 1.0, 1.0)))
        drag(page, (.2, .5), (.8, .5))
        click(page, "Rubber"); click(page, "Large")
        drag(page, (.15, .5), (.85, .5))
        check("Rubber over the Blur stroke puts the original picture back", stats(page, (.3, .47, .7, .53))["range"] > 60 and region_equal(page, "__mid", (.3, .47, .7, .53)))
        click(page, "Undo")
        check("Undo of the rubber brings the blur back", stats(page, (.3, .47, .7, .53))["range"] <= 14)
        close_editor(page)

        print("\n--- 5. Done saves the blurred picture; closing lets go of every canvas ---")
        page.evaluate("""() => { window.__cv = []; const proto = HTMLCanvasElement.prototype; window.__origGet = proto.getContext;
            proto.getContext = function (...a) { if (window.__cv.indexOf(this) < 0) window.__cv.push(this); return window.__origGet.apply(this, a); }; }""")
        open_editor(page, "noise")
        click(page, "Blur"); click(page, "Large")
        drag(page, (.1, .5), (.9, .5))
        click(page, "Done")
        page.wait_for_function("() => window.__res !== null", timeout=8000)
        res = page.evaluate("""async () => { const r = window.__res; if (r.status !== 'edited') return { status: r.status };
            const img = await new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.src = URL.createObjectURL(r.blob); });
            const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
            const range = (x0, y0, x1, y1) => { const d = x.getImageData(x0, y0, x1 - x0, y1 - y0).data; let lo = 255, hi = 0; for (let i = 0; i < d.length; i += 4) { lo = Math.min(lo, d[i]); hi = Math.max(hi, d[i]); } return hi - lo; };
            return { status: r.status, type: r.blob.type, w: img.width, h: img.height, inside: range(120, 140, 280, 160), outside: range(0, 0, 400, 30) }; }""")
        check("Done gives an edited picture: blurred inside the stroke, still detailed outside", res.get("status") == "edited" and res["type"] == "image/jpeg" and res["inside"] <= 30 and res["outside"] >= 80, res)
        left = page.evaluate("() => ({ open: PhotoEditor.isOpen(), state: PhotoEditor._state(), canvases: window.__cv.filter(c => c.isConnected).length })")
        check("the editor closed and holds nothing", left["open"] is False and left["state"] is None and left["canvases"] == 0, left)
        open_editor(page, "noise")
        page.evaluate("() => { window.__cv.length = 0; }")
        click(page, "Blur"); click(page, "Large"); drag(page, (.1, .5), (.9, .5))
        close_editor(page)
        freed = page.evaluate("() => window.__cv.map(c => c.width + 'x' + c.height)")
        check("every extra canvas made for Blur is already empty (0 by 0) once the editor is closed", len(freed) >= 5 and all(f == "0x0" for f in freed), freed)
        page.evaluate("() => { HTMLCanvasElement.prototype.getContext = window.__origGet; }")

        print("\n--- 6. Layouts: 390 and 360 px, dark and light ---")
        for width, height in ((390, 844), (360, 640)):
            for appearance in ("dark", "light"):
                ctx2 = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                pg = ctx2.new_page()
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                seed(pg, appearance)
                open_editor(pg, "halves")
                click(pg, "Blur"); click(pg, "Large")
                drag(pg, (.1, .5), (.9, .5)); drag(pg, (.2, .25), (.8, .3))
                fit = pg.evaluate("""() => { const vw = innerWidth, vh = innerHeight; const bad = [...document.querySelectorAll('.pe button')].filter(b => { const r = b.getBoundingClientRect();
                        return r.width < 44 || r.height < 44 || r.left < 0 || r.right > vw + .5 || r.bottom > vh + .5; }).map(b => b.textContent);
                    const cv = document.querySelector('.pe-canvas').getBoundingClientRect(); return { bad, sideways: document.documentElement.scrollWidth > vw || document.querySelector('.pe').scrollWidth > vw, canvasH: cv.height, canvasW: cv.width }; }""")
                check(f"{width} px {appearance}: no sideways scroll, every button 44 px or more and on screen, the picture still has room", not fit["bad"] and not fit["sideways"] and fit["canvasH"] >= 150, fit)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True)
                    pg.screenshot(path=os.path.join(SHOTS, f"pe1c_blur_{width}_{appearance}.png"))
                click(pg, "Skip")
                ctx2.close()

        print("\n--- 7. Old Safari: the canvas filter setting removed ---")
        ctx3 = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        ctx3.add_init_script("delete CanvasRenderingContext2D.prototype.filter;")
        pg = ctx3.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        seed(pg)
        check("in this page the canvas really has no filter setting", pg.evaluate("!('filter' in document.createElement('canvas').getContext('2d'))"))
        open_editor(pg, "stripes")
        click(pg, "Blur"); click(pg, "Large")
        for y in (.3, .5, .7): drag(pg, (.05, y), (.95, y))
        inside = stats(pg, (.3, .45, .7, .55))
        check("Blur still works there: the stripes inside the stroke are flat", inside["range"] <= 8 and 118 <= inside["mean"] <= 138, inside)
        click(pg, "Black out")
        check("and switching to Black out works there too", stats(pg)["dark"] > 1000)
        click(pg, "Skip")
        check("the editor's code never uses the canvas filter setting", not re.search(r"\bctx\.filter\b|\.filter\s*=|filter\s*:\s*['\"`]", src))
        ctx3.close()

        check("no console errors or page errors", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    raise SystemExit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
