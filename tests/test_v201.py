"""PE1b (v201): the photo editor, part 1b. Adding photos to a unit asks "Edit this image?"; Edit steps through the photos in a full-screen
editor where painting blacks out the background; Done keeps the unedited picture inside the photo's record.
(PE1d, v202: Done after painting now asks "Keep the original too?" first. This test answers Keep, so every check below about what is
stored still holds. The question itself is tested in test_v202.py.)

Uses a made-up picture with known colours (left half red, right half blue), so every pixel check has a known answer.
Set SOG_SHOTS to a folder to also save screenshots there (nothing is written otherwise)."""
import json, os, struct, sys, zlib
from playwright.sync_api import sync_playwright
from launch_helpers import app_ready, leave_launch, quiet
from common import open_unit_details

PORT = os.environ.get("SOG_PORT", "8765")
URL = f"http://localhost:{PORT}/index.html"
SHOTS = os.environ.get("SOG_SHOTS")
results = []
errors = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def png(width, height, left, right):
    """A plain PNG made here: the left half one colour, the right half another."""
    half = width // 2
    row = b"\x00" + bytes(left) * half + bytes(right) * (width - half)
    raw = row * height
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

RED, BLUE, GREEN, GREY = (200, 40, 40), (40, 40, 200), (40, 200, 40), (120, 120, 120)
def file(name, left=RED, right=BLUE, w=400, h=300):
    return {"name": name, "mimeType": "image/png", "buffer": png(w, h, left, right)}

STAGES = ["Unassembled", "Part assembled", "Assembled", "Primed", "Part painted", "Tabletop ready", "Needs touch-ups", "Display ready"]
UNITS = [
    {"id": 1, "name": "Intercessors", "hobby": "40K", "faction": "Ultramarines", "stage": 3, "count": 5},
    {"id": 2, "name": "Hero band", "hobby": "40K", "faction": "Orks", "stage": 1, "count": 3, "each": True, "stages": [0, 2, 4]},
]

def seed(page, appearance="dark"):
    page.goto(URL)
    page.evaluate("""async ([u, s]) => { localStorage.clear();
        localStorage.setItem('mini-tracker-models', JSON.stringify(u));
        localStorage.setItem('shades-of-grey-settings', JSON.stringify(s));
        await new Promise(done => { const r = indexedDB.deleteDatabase('shades-of-grey-photos'); r.onsuccess = r.onerror = r.onblocked = () => done(); }); }""",
                  [UNITS, {"palette": "ice", "tab": "units", "stages": STAGES, "doneFrom": 5, "examplesChecked": True, "appearance": appearance}])
    page.reload()
    app_ready(page)
    leave_launch(page)

def pick(page, uid, files):
    open_unit_details(page, f'#view-units li.unit[data-id="{uid}"]')
    quiet(page)
    page.locator(f'#view-units :is(li.unit, .unit-side-card)[data-id="{uid}"] input[type="file"][accept="image/*"]').first.set_input_files(files=files)

def question(page):
    page.wait_for_selector("#dialog-yes", state="visible", timeout=4000)
    return page.evaluate("() => ({ text: document.getElementById('dialog-message').textContent, yes: document.getElementById('dialog-yes').textContent, no: document.getElementById('dialog-no').textContent })")

def editor_open(page):
    page.wait_for_selector(".pe .pe-canvas", state="visible", timeout=8000)
    page.wait_for_timeout(250)   # the first fit

def photos(page, uid):
    return page.evaluate("(uid) => (models.find(m => m.id === uid).photos || []).map(p => ({ ...p }))", uid)

def wait_photos(page, uid, n):
    page.wait_for_function("([uid, n]) => (models.find(m => m.id === uid).photos || []).length === n", arg=[uid, n], timeout=10000)
    page.wait_for_timeout(200)

def record(page, pid):
    return page.evaluate("async (id) => { const r = await getPhoto(id); return r ? { keys: Object.keys(r).sort(), orig: !!r.orig, origType: r.orig ? r.orig.type : '' } : null; }", pid)

def pixel(page, pid, which, fx, fy):
    return page.evaluate("""async ([id, which, fx, fy]) => { const r = await getPhoto(id); const img = await loadImage(r[which]);
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        return Array.from(x.getImageData(Math.min(img.width - 1, Math.floor(fx * img.width)), Math.min(img.height - 1, Math.floor(fy * img.height)), 1, 1).data).slice(0, 3); }""", [pid, which, fx, fy])

def near(px, rgb, tol=22):
    return all(abs(a - b) <= tol for a, b in zip(px, rgb))

def dark(px):
    return all(v <= 25 for v in px)

def canvas_px(page, fx, fy):
    return page.evaluate("""([fx, fy]) => { const c = document.querySelector('.pe-canvas'); const d = c.getContext('2d').getImageData(Math.floor(fx * c.width), Math.floor(fy * c.height), 1, 1).data; return [d[0], d[1], d[2]]; }""", [fx, fy])

def at(page, fx, fy):
    b = page.evaluate("() => { const r = document.querySelector('.pe-canvas').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    return b[0] + b[2] * fx, b[1] + b[3] * fy

def drag(page, a, b, steps=14):
    x0, y0 = at(page, *a); x1, y1 = at(page, *b)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move(x1, y1, steps=steps); page.mouse.up()

def tap(page, f):
    x, y = at(page, *f)
    page.mouse.move(x, y); page.mouse.down(); page.mouse.up()

def choose(page, label):
    page.click(f'.pe button:has-text("{label}")')

def editors(page):
    return page.evaluate("() => document.querySelectorAll('.pe').length")

def answer_keep(page):
    """PE1d: after painting, Done asks 'Keep the original too?'. These PE1b checks are about the kept original, so answer Keep."""
    question(page)
    page.click("#dialog-yes")

def shot(page, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, name))

def start_edit(page, uid, files):
    pick(page, uid, files)
    question(page)
    page.click("#dialog-yes")
    editor_open(page)

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        seed(page)

        print("\n--- 1. The question, and Not now ---")
        pick(page, 1, [file("a.png"), file("b.png", GREEN, GREEN)])
        q = question(page)
        check("several photos ask 'Edit these images?' with Edit and Not now", q == {"text": "Edit these images?", "yes": "Edit", "no": "Not now"}, q)
        page.click("#dialog-no")
        wait_photos(page, 1, 2)
        ph = photos(page, 1)
        r0 = record(page, ph[0]["id"])
        check("Not now saves both photos as before: no kept flag, no original in the record", all("kept" not in n for n in ph) and r0["keys"] == ["full", "id", "thumb"] and not r0["orig"], (ph, r0))
        check("Not now opened no editor", editors(page) == 0 and page.evaluate("!PhotoEditor.isOpen()"))
        check("the photos are unchanged pictures (left red, right blue)", near(pixel(page, ph[0]["id"], "full", .25, .5), RED) and near(pixel(page, ph[0]["id"], "full", .75, .5), BLUE))
        page.evaluate("() => setCoverPhoto(models.find(m => m.id === 1), models.find(m => m.id === 1).photos[0].id)")
        cover = page.evaluate("models.find(m => m.id === 1).coverPhoto")

        print("\n--- 2. Edit, Done with nothing painted ---")
        pick(page, 1, [file("c.png")])
        check("one photo asks 'Edit this image?'", question(page)["text"] == "Edit this image?")
        page.click("#dialog-yes")
        editor_open(page)
        check("the editor is a full-screen layer with no step count for one photo", page.evaluate("() => { const r = document.querySelector('.pe').getBoundingClientRect(); return r.width === innerWidth && r.height === innerHeight && document.querySelector('.pe-title').textContent === ''; }"))
        page.click(".pe button:has-text('Done')")
        wait_photos(page, 1, 3)
        ph = photos(page, 1)
        check("Done with nothing painted saves a normal photo, asks nothing and keeps no original",
              not page.evaluate("!document.getElementById('dialog-backdrop').classList.contains('hidden')") and "kept" not in ph[2] and record(page, ph[2]["id"])["keys"] == ["full", "id", "thumb"], (ph[2], record(page, ph[2]["id"])))
        check("the editor closed and let go of everything", editors(page) == 0 and page.evaluate("PhotoEditor._state() === null"))

        print("\n--- 3. Paint, then Done (and the date, stage and cover do not change) ---")
        start_edit(page, 1, [file("d.png")])
        check("a second editor cannot be opened while one is open", page.evaluate("PhotoEditor.open({ blob: new Blob([]) }).then(() => 'opened', () => 'refused')") == "refused" and editors(page) == 1)
        before_top = canvas_px(page, .25, .1)
        choose(page, "Large")
        drag(page, (.1, .5), (.4, .5))
        check("Black out: the painted area is black on the screen and the unpainted area is exactly as before",
              dark(canvas_px(page, .25, .5)) and canvas_px(page, .25, .1) == before_top and near(canvas_px(page, .25, .1), RED) and near(canvas_px(page, .75, .5), BLUE), (canvas_px(page, .25, .5), canvas_px(page, .25, .1)))
        page.evaluate("() => { models.find(m => m.id === 1).stage = 6; }")   # the unit moves on while the editor is open
        page.click(".pe button:has-text('Done')")
        answer_keep(page)
        wait_photos(page, 1, 4)
        ph = photos(page, 1)
        new = ph[3]
        rec = record(page, new["id"])
        check("the saved photo is the edited picture: black where painted, the rest as it was",
              dark(pixel(page, new["id"], "full", .25, .5)) and near(pixel(page, new["id"], "full", .25, .1), RED) and near(pixel(page, new["id"], "full", .75, .5), BLUE))
        check("an original is stored in the same record and the note says kept", rec["keys"] == ["full", "id", "orig", "thumb"] and rec["origType"] == "image/jpeg" and new.get("kept") is True, (rec, new))
        check("the stored original is the unedited picture", near(pixel(page, new["id"], "orig", .25, .5), RED) and near(pixel(page, new["id"], "orig", .75, .5), BLUE))
        check("the thumbnail is made from the edited picture", page.evaluate("""async (id) => { const r = await getPhoto(id); const img = await loadImage(r.thumb); const c = document.createElement('canvas');
            c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0); const d = x.getImageData(Math.floor(img.width * .25), Math.floor(img.height * .5), 1, 1).data; return d[0] < 40 && d[1] < 40 && d[2] < 40; }""", new["id"]))
        check("the question has been answered and closed", not page.evaluate("!document.getElementById('dialog-backdrop').classList.contains('hidden')"))   # PE1d: was "nothing was asked after Done" (PE1b kept silently)
        check("date and stage are the ones from when the photos were picked (stage 3, not the 6 it moved to meanwhile)", new["stage"] == 3 and new["date"] == page.evaluate("todayISO()"), new)
        check("cover choice and timeline order are unchanged (new photo last)", page.evaluate("models.find(m => m.id === 1).coverPhoto") == cover and page.evaluate("timeline(models.find(m => m.id === 1)).map(p => p.id)")[-1] == new["id"])
        page.evaluate("() => { models.find(m => m.id === 1).stage = 3; }")

        print("\n--- 4. Skip, the X, Escape and the Back arrow save the photo unedited ---")
        count = 4
        for how in ["Skip", "X", "Escape", "Back"]:
            start_edit(page, 1, [file(how + ".png")])
            drag(page, (.1, .5), (.4, .5))   # painted, but not saved
            if how == "Skip": page.click(".pe button:has-text('Skip')")
            elif how == "X": page.click(".pe-close")
            elif how == "Escape": page.keyboard.press("Escape")
            else:
                page.go_back()
            count += 1
            wait_photos(page, 1, count)
            n = photos(page, 1)[-1]
            check(f"{how}: the photo is saved unedited, with no kept flag and no original",
                  "kept" not in n and not record(page, n["id"])["orig"] and near(pixel(page, n["id"], "full", .25, .5), RED), (n, record(page, n["id"])))
            check(f"{how}: the editor is closed", editors(page) == 0)

        print("\n--- 5. Several photos step through in order, one editor at a time ---")
        start_edit(page, 1, [file("1.png", RED, RED), file("2.png", GREEN, GREEN), file("3.png", BLUE, BLUE)])
        total = 8
        check("the first of three shows '1 of 3' and nothing is saved yet", page.inner_text(".pe-title") == "1 of 3" and len(photos(page, 1)) == total, page.inner_text(".pe-title"))
        page.click(".pe button:has-text('Skip')")
        page.wait_for_function("() => document.querySelector('.pe-title') && document.querySelector('.pe-title').textContent === '2 of 3'", timeout=8000)
        page.wait_for_timeout(250)
        check("after Skip the first is saved and the second shows '2 of 3', with one editor only", len(photos(page, 1)) == total + 1 and editors(page) == 1 and page.evaluate("document.querySelectorAll('canvas.pe-canvas').length") == 1)
        drag(page, (.2, .5), (.8, .5))
        page.click(".pe button:has-text('Done')")
        answer_keep(page)
        page.wait_for_function("() => document.querySelector('.pe-title') && document.querySelector('.pe-title').textContent === '3 of 3'", timeout=8000)
        page.wait_for_timeout(250)
        check("after Done the second is saved (edited) and the third shows '3 of 3'", len(photos(page, 1)) == total + 2 and photos(page, 1)[-1].get("kept") is True)
        page.click(".pe button:has-text('Skip')")
        wait_photos(page, 1, total + 3)
        last3 = photos(page, 1)[-3:]
        check("they were saved in the order picked (red, green-edited, blue)",
              near(pixel(page, last3[0]["id"], "full", .5, .5), RED) and dark(pixel(page, last3[1]["id"], "full", .5, .5)) and near(pixel(page, last3[2]["id"], "full", .5, .5), BLUE))
        check("nothing is left open", editors(page) == 0 and page.evaluate("PhotoEditor._state() === null && document.querySelectorAll('canvas.pe-canvas').length === 0"))

        print("\n--- 6. Rubber and Undo ---")
        start_edit(page, 1, [file("r.png")])
        base = canvas_px(page, .25, .5)
        choose(page, "Large")
        drag(page, (.1, .5), (.4, .5))
        check("painting blacks out", dark(canvas_px(page, .25, .5)))
        choose(page, "Rubber")
        drag(page, (.1, .5), (.4, .5))
        check("the Rubber puts the original back", canvas_px(page, .25, .5) == base, (canvas_px(page, .25, .5), base))
        page.click(".pe button:has-text('Undo')")
        check("Undo takes the rubber stroke back", dark(canvas_px(page, .25, .5)))
        page.click(".pe button:has-text('Undo')")
        check("Undo takes the painting back", canvas_px(page, .25, .5) == base)
        check("with nothing left to undo, Undo and Reset are switched off", page.evaluate("() => [...document.querySelectorAll('.pe-buttons button')].filter(b => ['Undo', 'Reset'].includes(b.textContent)).every(b => b.disabled)"))
        choose(page, "Brush"); choose(page, "Small")
        xs = [0.06 + 0.075 * k for k in range(12)]
        for x in xs: tap(page, (x, .3))
        steps = page.evaluate("PhotoEditor._state().undoSteps")
        check("twelve small strokes are all kept for Undo (at least 10 are guaranteed)", steps >= 10 and steps == 12, steps)
        for _ in range(10): page.click(".pe button:has-text('Undo')")
        check("ten Undos take back the last ten strokes", all(not dark(canvas_px(page, x, .3)) for x in xs[2:]) and dark(canvas_px(page, xs[0], .3)))
        page.click(".pe button:has-text('Reset')")
        check("Reset takes all the paint off, and can itself be undone", not dark(canvas_px(page, xs[0], .3)))
        page.click(".pe button:has-text('Undo')")
        check("...Undo brings the paint back", dark(canvas_px(page, xs[0], .3)))
        page.click(".pe button:has-text('Skip')")
        wait_photos(page, 1, total + 4)

        print("\n--- 7. Undo memory stays under the cap ---")
        start_edit(page, 1, [file("big.png", RED, BLUE, 1200, 900)])
        for _ in range(24):
            tap(page, (.5, .5)); page.click(".pe button:has-text('Reset')")
        st = page.evaluate("PhotoEditor._state()")
        check("a 1200 px picture works at full size", st["w"] == 1200 and st["h"] == 900, st)
        check("24 full-picture steps are trimmed to about 20 MB, oldest first, never below 10 steps",
              st["undoBytes"] <= page.evaluate("PhotoEditor.UNDO_CAP_BYTES") and 10 <= st["undoSteps"] < 48, st)
        page.click(".pe-close")
        wait_photos(page, 1, total + 5)

        print("\n--- 8. A track-each-model unit: the model number is kept ---")
        open_unit_details(page, '#view-units li.unit[data-id="2"]')
        page.locator('#view-units :is(li.unit, .unit-side-card)[data-id="2"] select[aria-label="Which model is in the photo?"]').first.select_option("1")
        pick(page, 2, [file("m.png")])
        question(page); page.click("#dialog-yes"); editor_open(page)
        drag(page, (.1, .5), (.4, .5))
        page.click(".pe button:has-text('Done')")
        answer_keep(page)
        wait_photos(page, 2, 1)
        n2 = photos(page, 2)[0]
        check("model number and that model's own stage are kept on an edited photo", n2.get("model") == 1 and n2["stage"] == 2 and n2.get("kept") is True, n2)

        print("\n--- 9. Layout: tap sizes, no sideways scroll, 390 and 360 px, dark and light ---")
        for appearance in ["dark", "light"]:
            for width in [390, 360]:
                page.set_viewport_size({"width": width, "height": 800})
                seed(page, appearance)
                pick(page, 1, [file("l.png")])
                question(page)
                if SHOTS: page.wait_for_timeout(700)   # let the question finish fading in
                shot(page, f"pe1b-question-{width}-{appearance}.png")
                page.click("#dialog-yes"); editor_open(page)
                drag(page, (.12, .45), (.42, .55))
                shot(page, f"pe1b-editor-{width}-{appearance}.png")
                small = page.evaluate("""() => [...document.querySelectorAll('.pe button')].filter(b => { const r = b.getBoundingClientRect(); return r.width < 43.5 || r.height < 43.5; }).map(b => b.textContent)""")
                fits = page.evaluate("""() => { const c = document.querySelector('.pe-canvas').getBoundingClientRect(), s = document.querySelector('.pe-controls').getBoundingClientRect();
                    return c.left >= 0 && c.right <= innerWidth + 0.5 && c.bottom <= s.top + 0.5 && s.bottom <= innerHeight + 0.5; }""")
                check(f"{width} px {appearance}: every control is at least 44 px, the picture fits, nothing scrolls sideways",
                      not small and fits and page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (small, fits))
                check(f"{width} px {appearance}: the editor uses the dark Classic colours whatever the app theme",
                      page.evaluate("getComputedStyle(document.querySelector('.pe')).backgroundColor") == "rgb(5, 9, 17)")
                touch = page.evaluate("getComputedStyle(document.querySelector('.pe-canvas')).touchAction")
                check(f"{width} px {appearance}: painting never scrolls the page (touch-action none)", touch == "none", touch)
                page.click(".pe button:has-text('Skip')")
                wait_photos(page, 1, 1)

        check("no page errors or console errors", not errors, errors[:3])
        browser.close()
    bad = results.count(False)
    print(f"\n{len(results) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)

main()
