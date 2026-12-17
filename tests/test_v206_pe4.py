"""PE4 (v206): the photo editor's third effect, Colour. Black out | Blur | Colour; Colour shows one row of swatches and fills the painted
area with a plain colour. Photos made inside the page: left half red, right half blue. Set SOG_SHOTS to a folder to save screenshots there."""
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

OPEN = """([index, count]) => { const cv = document.createElement('canvas'); cv.width = 400; cv.height = 300; const x = cv.getContext('2d');
    x.fillStyle = 'rgb(200,40,40)'; x.fillRect(0, 0, 200, 300); x.fillStyle = 'rgb(40,40,200)'; x.fillRect(200, 0, 200, 300);
    return new Promise(r => cv.toBlob(b => { window.__result = PhotoEditor.open({ blob: b, index, count }); r(true); }, 'image/png')); }"""
RED, BLUE = (200, 40, 40), (40, 40, 200)

def px(page, fx, fy):
    return page.evaluate("""([fx, fy]) => { const c = document.querySelector('.pe-canvas'); const d = c.getContext('2d').getImageData(Math.floor(fx * c.width), Math.floor(fy * c.height), 1, 1).data; return [d[0], d[1], d[2]]; }""", [fx, fy])

def drag(page, x0, y0, x1, y1):
    b = page.locator(".pe-canvas").bounding_box()
    page.mouse.move(b["x"] + b["width"] * x0, b["y"] + b["height"] * y0)
    page.mouse.down()
    page.mouse.move(b["x"] + b["width"] * (x0 + x1) / 2, b["y"] + b["height"] * (y0 + y1) / 2, steps=4)
    page.mouse.move(b["x"] + b["width"] * x1, b["y"] + b["height"] * y1, steps=4)
    page.mouse.up()

def chip(page, name): page.locator(f'.pe-row .chip:text-is("{name}")').click()
def swatch(page, name): page.locator(f'.pe-swatch[aria-label="{name}"]').click()
def start(page, index=0, count=1):
    page.evaluate(OPEN, [index, count]); page.wait_for_selector(".pe-canvas")
    page.locator('.pe-row .chip:text-is("Large")').click()
def finish(page):
    page.locator(".pe-buttons button:text-is('Skip')").click(); page.wait_for_selector(".pe", state="detached")

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (390, 360):
        page = browser.new_page(viewport={"width": width, "height": 780}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
        page.goto(URL); page.evaluate("localStorage.clear()"); page.reload(); app_ready(page); leave_launch(page)
        start(page)
        labels = page.locator('.pe-row[aria-label="Effect"] .chip').all_inner_texts()
        check(f"{width}: effect chips are Black out, Blur, Colour", labels == ["Black out", "Blur", "Colour"], labels)
        check(f"{width}: swatch row hidden until Colour is chosen", page.locator(".pe-swatches").is_hidden())
        drag(page, .2, .5, .35, .5)
        before_out = px(page, .85, .5)
        dark = px(page, .27, .5)
        check(f"{width}: Black out still darkens the painted area", all(v < 40 for v in dark), dark)
        chip(page, "Colour")
        names = page.locator(".pe-swatch").evaluate_all("els => els.map(e => e.getAttribute('aria-label') || e.title)")
        check(f"{width}: swatch names are there", names == ["White", "Light grey", "Mid grey", "Dark slate", "Cold blue", "Theme background", "Theme accent", "Custom colour"], names)
        check(f"{width}: first swatch (White) is chosen at once and fills the painted area", px(page, .27, .5) == [255, 255, 255], px(page, .27, .5))
        check(f"{width}: unpainted pixels are unchanged", px(page, .85, .5) == before_out == list(BLUE) and px(page, .05, .1) == list(RED))
        sizes = page.locator(".pe-swatch").evaluate_all("els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height, r.right]; })")
        check(f"{width}: every swatch is 44 px or more and fits across", all(a >= 44 and b >= 44 and r <= width for a, b, r in sizes), sizes)
        check(f"{width}: no sideways scroll", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        if SHOTS:
            page.screenshot(path=os.path.join(SHOTS, f"pe4_{width}.png"))
        if width == 390:
            for name, rgb in [("Light grey", (0xcf, 0xd4, 0xda)), ("Mid grey", (0x80, 0x87, 0x90)), ("Dark slate", (0x2a, 0x35, 0x40)), ("Cold blue", (0x3b, 0x6e, 0xa5))]:
                swatch(page, name)
                check(f"{name} gives its exact colour", px(page, .27, .5) == list(rgb), px(page, .27, .5))
            check("selected swatch shows a tick, not colour alone", page.evaluate("getComputedStyle(document.querySelector('.pe-swatch[aria-pressed=true]'), '::after').content") != "none")
            theme = page.evaluate("""() => { const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d');
                const g = (v) => { x.fillStyle = getComputedStyle(document.documentElement).getPropertyValue(v).trim(); x.fillRect(0, 0, 1, 1); return Array.from(x.getImageData(0, 0, 1, 1).data).slice(0, 3); };
                return [g('--background'), g('--accent')]; }""")
            swatch(page, "Theme background"); check("theme background swatch gives the theme's background", px(page, .27, .5) == theme[0], (px(page, .27, .5), theme))
            swatch(page, "Theme accent"); check("theme accent swatch gives the theme's accent", px(page, .27, .5) == theme[1], (px(page, .27, .5), theme))
            page.locator(".pe-custom-input").evaluate("e => { e.value = '#12ab34'; e.dispatchEvent(new Event('input', { bubbles: true })); }")
            check("Custom uses the picked colour", px(page, .27, .5) == [0x12, 0xab, 0x34], px(page, .27, .5))
            check("Custom shows as selected", page.evaluate("document.querySelector('.pe-swatch-custom').classList.contains('is-selected')"))
            # switching effects redraws the whole painted area
            chip(page, "Blur"); blur_px = px(page, .27, .5)
            check("Blur redraws the painted area", blur_px != [0x12, 0xab, 0x34] and not all(v < 40 for v in blur_px), blur_px)
            chip(page, "Black out"); check("Black out redraws it dark again", all(v < 40 for v in px(page, .27, .5)), px(page, .27, .5))
            chip(page, "Colour"); check("Colour keeps the chosen colour when you come back", px(page, .27, .5) == [0x12, 0xab, 0x34], px(page, .27, .5))
            # rubber and undo with Colour
            page.locator('.pe-row .chip:text-is("Rubber")').click(); drag(page, .2, .5, .35, .5)
            check("Rubber brings the original back under Colour", px(page, .27, .5) == list(RED), px(page, .27, .5))
            page.locator(".pe-buttons button:text-is('Undo')").click()
            check("Undo of the rubber puts the colour back", px(page, .27, .5) == [0x12, 0xab, 0x34], px(page, .27, .5))
            page.locator('.pe-row .chip:text-is("Brush")').click(); drag(page, .6, .3, .8, .3)
            check("Brush paints the colour on the other side too", px(page, .7, .3) == [0x12, 0xab, 0x34], px(page, .7, .3))
            page.locator(".pe-buttons button:text-is('Undo')").click()
            check("Undo removes that stroke", px(page, .7, .3) == list(BLUE), px(page, .7, .3))
            finish(page)
            # carry over inside a pick, reset on the next
            start(page, 0, 2); chip(page, "Colour"); swatch(page, "Cold blue"); finish(page)
            start(page, 1, 2); drag(page, .2, .5, .35, .5)
            check("next photo in the pick keeps Colour and its swatch", page.evaluate("PhotoEditor._state().effect") == "colour" and px(page, .27, .5) == [0x3b, 0x6e, 0xa5], px(page, .27, .5))
            check("the kept swatch shows as selected", page.locator('.pe-swatch[aria-label="Cold blue"]').get_attribute("aria-pressed") == "true")
            finish(page)
            start(page, 0, 1)
            check("a new pick starts fresh on Black out", page.evaluate("PhotoEditor._state().effect") == "blackout" and page.locator(".pe-swatches").is_hidden())
            finish(page)
        page.close()
    browser.close()

check("no console errors", not errors, errors[:3])
print(f"{sum(results)}/{len(results)} passed")
raise SystemExit(0 if all(results) else 1)
