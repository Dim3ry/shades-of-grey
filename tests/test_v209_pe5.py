"""PE5 (v209): photo editor part 5, zoom and move. Two fingers pinch to zoom and drag to move; one finger still paints or taps; a second
finger cancels a stroke without a mark or an Undo step. Zoom in, Zoom out and Fit buttons; mouse wheel zooms around the pointer; arrow keys
move the picture while zoomed. 1x to 8x, the picture can never be lost off screen, painting and Select taps land under the finger at any zoom,
the brush keeps its size on the screen. Zoom is not saved. Photos are made inside the page. Set SOG_SHOTS to a folder to save screenshots."""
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

# Grey 400 x 300 picture with a thin green stripe, 10 pixels wide, down the middle (x 195 to 205): too thin to hit at Fit, easy at 4x.
OPEN = """([index, count]) => { const cv = document.createElement('canvas'); cv.width = 400; cv.height = 300; const x = cv.getContext('2d');
    x.fillStyle = 'rgb(100,100,100)'; x.fillRect(0, 0, 400, 300); x.fillStyle = 'rgb(40,200,40)'; x.fillRect(195, 0, 10, 300);
    return new Promise(r => cv.toBlob(b => { window.__result = PhotoEditor.open({ blob: b, index, count }); r(true); }, 'image/png')); }"""

def state(page): return page.evaluate("PhotoEditor._state()")
def start(page, index=0, count=1):
    page.evaluate(OPEN, [index, count]); page.wait_for_selector(".pe-canvas"); page.wait_for_timeout(150)
def finish(page):
    page.locator(".pe-buttons button:text-is('Skip')").click(); page.wait_for_selector(".pe", state="detached")
def btn(page, name): return page.get_by_role("button", name=name, exact=True)
def chip(page, name): page.locator(f'.pe-row .chip:text-is("{name}")').click()
def px(page, x, y):   # a picture pixel
    return page.evaluate("([x, y]) => Array.from(document.querySelector('.pe-canvas').getContext('2d').getImageData(x, y, 1, 1).data).slice(0, 3)", [x, y])
def dark(p): return all(v < 40 for v in p)
def geometry(page):   # where the picture is on the screen, and how big it is at Fit
    return page.evaluate("""() => { const c = document.querySelector('.pe-canvas'), r = c.getBoundingClientRect(), s = document.querySelector('.pe-stage').getBoundingClientRect();
        return { left: r.left, top: r.top, w: r.width, h: r.height, fitW: parseFloat(c.style.width), fitH: parseFloat(c.style.height),
                 cx: s.left + s.width / 2, cy: s.top + s.height / 2, sl: s.left, st: s.top, sr: s.right, sb: s.bottom }; }""")
def screen_to_picture(g, z, sx, sy):   # worked out from the stage centre and the Fit size (not from the canvas box the app uses)
    return (200 + (sx - g["cx"]) * 400 / (g["fitW"] * z), 150 + (sy - g["cy"]) * 300 / (g["fitH"] * z))
def stroke(page, x0, y0, x1, y1):
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=3); page.mouse.move(x1, y1, steps=3); page.mouse.up()
def finger(page, kind, pid, x, y, primary):
    page.evaluate("""([kind, pid, x, y, primary]) => { const c = document.querySelector('.pe-canvas');
        c.dispatchEvent(new PointerEvent(kind, { clientX: x, clientY: y, pointerId: pid, pointerType: 'touch', isPrimary: primary, bubbles: true, cancelable: true })); }""", [kind, pid, x, y, primary])

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (390, 360):
        page = browser.new_page(viewport={"width": width, "height": 780}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
        page.goto(URL); page.evaluate("localStorage.clear()"); page.reload(); app_ready(page); leave_launch(page)
        start(page)
        chip(page, "Small")

        print(f"\n--- {width}: buttons ---")
        boxes = page.evaluate("""() => ['Zoom in', 'Zoom out', 'Fit'].map(n => { const b = document.querySelector('.pe-zoom button[aria-label="' + n + '"]'); const r = b.getBoundingClientRect();
            return [r.width, r.height, r.left, r.right, r.top]; })""")
        close = page.evaluate("(() => { const r = document.querySelector('.pe-close').getBoundingClientRect(); return [r.left, r.right]; })()")
        check(f"{width}: Zoom in, Zoom out and Fit are 44 px or more, on screen, and do not touch the close button",
              all(b[0] >= 44 and b[1] >= 44 and b[2] >= 0 and b[3] <= close[0] for b in boxes), (boxes, close))
        check(f"{width}: all three have accessible names and no sideways scroll",
              all(btn(page, n).count() == 1 for n in ("Zoom in", "Zoom out", "Fit")) and page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

        print(f"\n--- {width}: Zoom in, Zoom out, Fit, limit ---")
        check("starts at Fit (1x)", state(page)["zoom"] == 1 and page.evaluate("document.querySelector('.pe-canvas').style.transform") == "")
        g1 = geometry(page)
        btn(page, "Zoom in").click()
        check("Zoom in doubles the zoom, and the picture grows on screen", state(page)["zoom"] == 2 and abs(geometry(page)["w"] - 2 * g1["w"]) < 1, (state(page)["zoom"], geometry(page)["w"], g1["w"]))
        btn(page, "Zoom in").click(); btn(page, "Zoom in").click(); btn(page, "Zoom in").click()
        check("zoom stops at 8x", state(page)["zoom"] == 8, state(page)["zoom"])
        check("the picture stays inside the editor frame (clipped, controls still reachable)",
              page.evaluate("""() => { const s = document.querySelector('.pe-stage').getBoundingClientRect(), b = document.querySelector('.pe-buttons button').getBoundingClientRect(); return b.top >= s.bottom - 0.5; }"""))
        btn(page, "Zoom out").click()
        check("Zoom out halves it", state(page)["zoom"] == 4, state(page)["zoom"])
        btn(page, "Fit").click()
        check("Fit goes back to the whole picture", state(page)["zoom"] == 1 and state(page)["panX"] == 0 and abs(geometry(page)["w"] - g1["w"]) < 1)
        btn(page, "Zoom out").click()
        check("Zoom out at Fit does nothing", state(page)["zoom"] == 1)

        print(f"\n--- {width}: painting lands under the finger when zoomed ---")
        stroke(page, g1["cx"] - 40, g1["cy"], g1["cx"] + 40, g1["cy"])
        at_fit = state(page)["painted"]
        btn(page, "Undo").click()
        btn(page, "Zoom in").click(); btn(page, "Zoom in").click()   # 4x, around the middle of the picture
        g = geometry(page)
        sx, sy = g["cx"] + 30, g["cy"] - 20
        ex, ey = screen_to_picture(g, 4, sx, sy)
        stroke(page, sx, sy, sx + 20, sy)
        ex2, _ = screen_to_picture(g, 4, sx + 20, sy)
        near = px(page, round((ex + ex2) / 2), round(ey)); far = px(page, round(ex + 40), round(ey))
        check("the stroke is dark at the picture spot worked out from the screen position", dark(near), (near, ex, ey))
        check("and not 40 picture pixels away", not dark(far), far)
        zoomed = state(page)["painted"]
        check("the same Small brush covers far fewer picture pixels at 4x than at Fit (it keeps its size on the screen)", zoomed * 4 < at_fit, (zoomed, at_fit))
        check("Undo takes back the zoomed stroke", (btn(page, "Undo").click() or True) and state(page)["painted"] == 0)
        if width == 360:   # the rest is the same at any width; 360 px only checks the layout, the buttons and zoomed painting
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                page.screenshot(path=os.path.join(SHOTS, "pe5_360_zoomed.png"))
            finish(page); page.close(); continue

        print(f"\n--- {width}: Select tap when zoomed ---")
        chip(page, "Select")
        sx = g["cx"] + 10   # about 3 picture pixels right of the middle: on the stripe at 4x, but 11 picture pixels (off the stripe) at Fit
        page.mouse.click(sx, g["cy"])
        s = state(page)["painted"]
        check("a tap on the thin stripe at 4x selects the stripe only", 1000 < s < 6000 and dark(px(page, 200, 150)) and not dark(px(page, 100, 150)), (s, px(page, 200, 150)))
        btn(page, "Undo").click(); btn(page, "Fit").click()
        page.mouse.click(g1["cx"] + 10, g1["cy"])
        check("the same tap at Fit lands on the grey and selects the big area", state(page)["painted"] > 50000, state(page)["painted"])
        btn(page, "Undo").click()
        chip(page, "Brush")

        print(f"\n--- {width}: moving the picture ---")
        btn(page, "Zoom in").click(); btn(page, "Zoom in").click(); btn(page, "Zoom in").click()
        g8 = geometry(page)
        for _ in range(40): page.keyboard.press("ArrowRight")
        g = geometry(page)
        check("arrow keys move the view while zoomed", state(page)["panX"] < 0 and g["left"] < g8["left"], (state(page)["panX"], g["left"], g8["left"]))
        check("many presses later some of the picture is still on screen", g["left"] + g["w"] >= g["sl"] + 40, (g["left"], g["w"], g["sl"]))
        for _ in range(60): page.keyboard.press("ArrowUp")
        for _ in range(60): page.keyboard.press("ArrowLeft")
        g = geometry(page)
        check("the other way too: still on screen at both ends", g["left"] <= g["sr"] - 40 and g["top"] + g["h"] >= g["st"] + 40 and g["top"] <= g["sb"] - 40, g)
        btn(page, "Fit").click()
        px0 = state(page)["panX"]
        page.keyboard.press("ArrowLeft")
        check("arrow keys do nothing at Fit", state(page)["panX"] == px0 == 0)
        page.locator(".pe-canvas").hover(position={"x": 20, "y": 20})
        page.keyboard.press("Home") if False else None

        print(f"\n--- {width}: mouse wheel ---")
        g = geometry(page)
        mx, my = g["left"] + g["w"] * 0.3, g["top"] + g["h"] * 0.6
        before = screen_to_picture(g, 1, mx, my)
        page.mouse.move(mx, my); page.mouse.wheel(0, -300)
        z = state(page)["zoom"]; g2 = geometry(page)
        after = screen_to_picture(g2, z, mx, my) if False else None
        # the picture point under the pointer, from the canvas box now
        under = ((mx - g2["left"]) * 400 / g2["w"], (my - g2["top"]) * 300 / g2["h"])
        check("wheel up zooms in", z > 1.3, z)
        check("and the point under the pointer stays under it", abs(under[0] - before[0]) < 1.5 and abs(under[1] - before[1]) < 1.5, (under, before))
        page.mouse.wheel(0, 5000)
        check("wheel down zooms back out, not past Fit", state(page)["zoom"] == 1)

        print(f"\n--- {width}: two fingers ---")
        cx, cy = g1["cx"], g1["cy"]
        finger(page, "pointerdown", 11, cx - 40, cy, True)
        stroke_on = state(page)["painted"]
        finger(page, "pointermove", 11, cx - 30, cy + 5, True)
        mid = state(page)["painted"]
        finger(page, "pointerdown", 12, cx + 40, cy, False)
        check("a stroke was being drawn by one finger", stroke_on > 0 and mid >= stroke_on, (stroke_on, mid))
        check("the second finger took it back: nothing painted, no Undo step", state(page)["painted"] == 0 and state(page)["undoSteps"] == 0, state(page))
        finger(page, "pointermove", 11, cx - 80, cy, True); finger(page, "pointermove", 12, cx + 80, cy, False)
        z = state(page)["zoom"]
        want = 160 / (70 ** 2 + 5 ** 2) ** .5   # the fingers were 70.2 px apart when the pinch began, and are 160 px apart now
        check("spreading the fingers zooms by the ratio of the distances", abs(z - want) < 0.05, (z, want))
        check("and paints nothing", state(page)["painted"] == 0)
        finger(page, "pointermove", 11, cx - 50, cy + 30, True); finger(page, "pointermove", 12, cx + 110, cy + 30, False)
        check("moving both fingers moves the picture with them", state(page)["panY"] > 15, (state(page)["panX"], state(page)["panY"]))
        finger(page, "pointerup", 12, cx + 110, cy + 30, False)
        finger(page, "pointermove", 11, cx - 20, cy + 10, True)
        finger(page, "pointerup", 11, cx - 20, cy + 10, True)
        check("lifting the fingers leaves no mark and no Undo step", state(page)["painted"] == 0 and state(page)["undoSteps"] == 0 and state(page)["zoom"] > 1, state(page))
        finger(page, "pointerdown", 13, 1, 1, True); finger(page, "pointerup", 13, 1, 1, True)
        stroke(page, cx - 40, cy, cx + 40, cy)
        check("one finger still paints afterwards", state(page)["painted"] > 0 and state(page)["undoSteps"] == 1)
        for i in range(4):   # a long pinch outwards, then a long drag: the zoom stays in range and the picture on screen
            finger(page, "pointerdown", 21, cx - 10, cy, True); finger(page, "pointerdown", 22, cx + 10, cy, False)
            finger(page, "pointermove", 21, cx - 1000, cy, True); finger(page, "pointermove", 22, cx + 1000, cy - 900 * (i % 2), False)
            finger(page, "pointerup", 22, 0, 0, False); finger(page, "pointerup", 21, 0, 0, True)
        g = geometry(page); z = state(page)["zoom"]
        check("a huge pinch stops at 8x and the picture is still on screen",
              z == 8 and g["left"] + g["w"] >= g["sl"] + 40 and g["left"] <= g["sr"] - 40 and g["top"] + g["h"] >= g["st"] + 40 and g["top"] <= g["sb"] - 40, (z, g))

        print(f"\n--- {width}: Undo, Reset, and a Select tap taken back by a second finger ---")
        btn(page, "Fit").click()
        btn(page, "Undo").click()
        check("Undo still takes back the stroke", state(page)["painted"] == 0 and state(page)["undoSteps"] == 0)
        btn(page, "Zoom in").click()
        stroke(page, cx - 40, cy + 30, cx + 40, cy + 30)
        btn(page, "Reset").click()
        check("Reset still clears it", state(page)["painted"] == 0)
        btn(page, "Undo").click()
        check("and Undo puts it back", state(page)["painted"] > 0)
        btn(page, "Reset").click(); btn(page, "Fit").click()
        chip(page, "Select")
        steps = state(page)["undoSteps"]
        finger(page, "pointerdown", 31, g1["cx"] + 100, g1["cy"], True)
        had = state(page)["painted"]
        finger(page, "pointerdown", 32, g1["cx"] - 100, g1["cy"], False)
        check("a Select tap made by a finger that then became a pinch is taken back", had > 50000 and state(page)["painted"] == 0 and state(page)["undoSteps"] == steps, (had, steps, state(page)))
        finger(page, "pointerup", 32, 0, 0, False); finger(page, "pointerup", 31, 0, 0, True)
        chip(page, "Brush")

        print(f"\n--- {width}: nothing saved changes ---")
        btn(page, "Zoom in").click()
        stroke(page, g1["cx"] - 40, g1["cy"], g1["cx"] + 40, g1["cy"])
        page.locator(".pe-buttons button:text-is('Done')").click()
        page.wait_for_selector(".pe", state="detached")
        out = page.evaluate("""async () => { const r = await window.__result; if (r.status !== 'edited') return { status: r.status };
            const bmp = await createImageBitmap(r.blob); return { status: r.status, w: bmp.width, h: bmp.height, type: r.blob.type }; }""")
        check("Done after painting zoomed gives the same 400 x 300 JPEG as before", out == {"status": "edited", "w": 400, "h": 300, "type": "image/jpeg"}, out)

        print(f"\n--- {width}: the next photo starts at Fit ---")
        start(page, 0, 2); btn(page, "Zoom in").click(); btn(page, "Zoom in").click(); finish(page)
        start(page, 1, 2)
        check("photo 2 of 2 starts at Fit", state(page)["zoom"] == 1 and state(page)["panX"] == 0 and page.evaluate("document.querySelector('.pe-canvas').style.transform") == "")
        btn(page, "Zoom in").click(); btn(page, "Zoom in").click()
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTS, f"pe5_{width}_zoomed.png"))
        finish(page)
        page.close()

    print("\n--- the Edit photo flow, 360 px, light ---")
    page = browser.new_page(viewport={"width": 360, "height": 780}, device_scale_factor=1)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    STAGES = ["Unassembled", "Part assembled", "Assembled", "Primed", "Part painted", "Tabletop ready", "Needs touch-ups", "Display ready"]
    UNITS = [{"id": 1, "name": "Intercessors", "hobby": "40K", "faction": "Ultramarines", "stage": 3, "count": 5}]
    page.goto(URL)
    page.evaluate("""async ([u, s]) => { localStorage.clear();
        localStorage.setItem('mini-tracker-models', JSON.stringify(u));
        localStorage.setItem('shades-of-grey-settings', JSON.stringify(s));
        await new Promise(done => { const r = indexedDB.deleteDatabase('shades-of-grey-photos'); r.onsuccess = r.onerror = r.onblocked = () => done(); }); }""",
                  [UNITS, {"palette": "ice", "tab": "units", "stages": STAGES, "doneFrom": 5, "examplesChecked": True, "appearance": "light"}])
    page.reload(); app_ready(page); leave_launch(page)
    pid = page.evaluate("""async () => { const mk = (c) => new Promise(r => { const cv = document.createElement('canvas'); cv.width = 400; cv.height = 300;
            const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 400, 300); cv.toBlob(r, 'image/jpeg', .9); });
        const f = await mk('rgb(40,40,200)'), t = await mk('rgb(40,40,200)'), id = newPhotoId(); await putPhotoWithOrig(id, f, t, undefined);
        const m = models.find(m => m.id === 1); m.photos = [...(m.photos || []), { id, date: '2026-10-05', stage: 4 }]; render(); return id; }""")
    page.evaluate("(id) => openLightbox(1, id)", pid)
    page.wait_for_selector("#viewer-body .panel-buttons", state="visible")
    page.click("#viewer-body .panel-buttons button:has-text('Edit photo')")
    page.wait_for_selector(".pe .pe-canvas", state="visible", timeout=8000); page.wait_for_timeout(250)
    check("Edit photo opens the editor at Fit with the zoom buttons", state(page)["zoom"] == 1 and btn(page, "Zoom in").is_visible())
    btn(page, "Zoom in").click(); btn(page, "Zoom in").click()
    g = geometry(page)
    stroke(page, g["cx"] - 30, g["cy"], g["cx"] + 30, g["cy"])
    check("zoomed painting works in the Edit photo flow", state(page)["zoom"] == 4 and state(page)["painted"] > 0)
    if SHOTS:
        page.screenshot(path=os.path.join(SHOTS, "pe5_edit_360_light.png"))
    page.click(".pe button:has-text('Skip')"); page.wait_for_selector(".pe", state="detached")
    page.close()
    browser.close()

check("no console errors", not errors, errors[:3])
print(f"{sum(results)}/{len(results)} passed")
raise SystemExit(0 if all(results) else 1)
