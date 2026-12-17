"""PE1d (v202): after painting, Done asks "Keep the original too?" (Keep / Delete). "Do this for the rest" applies the answer to the later
edited photos in the same pick. Closing the question counts as Keep. Delete stores no original and sets no kept flag.
Uses a made-up picture (left half red, right half blue). Set SOG_SHOTS to a folder to also save screenshots of the question there."""
import json, os, struct, sys, tempfile, zlib
from playwright.sync_api import sync_playwright
from launch_helpers import app_ready, leave_launch, quiet
from common import open_unit_details

PORT = os.environ.get("SOG_PORT", "8765")
URL = f"http://localhost:{PORT}/index.html"
SHOTS = os.environ.get("SOG_SHOTS")
results, errors = [], []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def png(width, height):
    half = width // 2
    raw = (b"\x00" + bytes((200, 40, 40)) * half + bytes((40, 40, 200)) * (width - half)) * height
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")

def files(n, tag="p"):
    return [{"name": f"{tag}{i}.png", "mimeType": "image/png", "buffer": png(400, 300)} for i in range(n)]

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

def pick(page, uid, fs):
    open_unit_details(page, f'#view-units li.unit[data-id="{uid}"]')
    quiet(page)
    page.locator(f'#view-units :is(li.unit, .unit-side-card)[data-id="{uid}"] input[type="file"][accept="image/*"]').first.set_input_files(files=fs)

def dialog_up(page):
    page.wait_for_selector("#dialog-yes", state="visible", timeout=6000)

def dialog(page):
    dialog_up(page)
    return page.evaluate("""() => ({ text: document.getElementById('dialog-message').textContent, yes: document.getElementById('dialog-yes').textContent,
        no: document.getElementById('dialog-no').textContent, tick: (document.querySelector('#dialog-pick .dialog-tick') || {}).textContent || null })""")

def dialog_open(page):
    return page.evaluate("!document.getElementById('dialog-backdrop').classList.contains('hidden')")

def editor_open(page):
    page.wait_for_selector(".pe .pe-canvas", state="visible", timeout=8000)
    page.wait_for_timeout(250)

def start_edit(page, uid, fs):
    pick(page, uid, fs)
    dialog_up(page)
    page.click("#dialog-yes")   # "Edit"
    editor_open(page)

def paint(page):
    b = page.evaluate("() => { const r = document.querySelector('.pe-canvas').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    page.mouse.move(b[0] + b[2] * .1, b[1] + b[3] * .5); page.mouse.down(); page.mouse.move(b[0] + b[2] * .4, b[1] + b[3] * .5, steps=10); page.mouse.up()

def done(page):
    page.click(".pe button:has-text('Done')")

def skip(page):
    page.click(".pe button:has-text('Skip')")

def next_photo(page, title):
    page.wait_for_function("t => document.querySelector('.pe-title') && document.querySelector('.pe-title').textContent === t", arg=title, timeout=8000)
    page.wait_for_timeout(250)

def photos(page, uid):
    return page.evaluate("(uid) => (models.find(m => m.id === uid).photos || []).map(p => ({ ...p }))", uid)

def wait_photos(page, uid, n):
    page.wait_for_function("([uid, n]) => (models.find(m => m.id === uid).photos || []).length === n", arg=[uid, n], timeout=10000)
    page.wait_for_timeout(200)

def rec(page, pid):
    return page.evaluate("async (id) => { const r = await getPhoto(id); return r ? { keys: Object.keys(r).sort(), origType: r.orig ? r.orig.type : '' } : null; }", pid)

def pixel(page, pid, which, fx, fy):
    return page.evaluate("""async ([id, which, fx, fy]) => { const r = await getPhoto(id); const img = await loadImage(r[which]);
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        return Array.from(x.getImageData(Math.floor(fx * img.width), Math.floor(fy * img.height), 1, 1).data).slice(0, 3); }""", [pid, which, fx, fy])

def dark(px): return all(v <= 45 for v in px)
def near(px, rgb, tol=25): return all(abs(a - b) <= tol for a, b in zip(px, rgb))

def kept(note): return note.get("kept") is True
def has_orig(page, note): return "orig" in rec(page, note["id"])["keys"]

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("dialog", lambda d: (errors.append("browser pop-up: " + d.message), d.dismiss()))
        seed(page)

        print("\n--- 1. Painting then Done asks the question; Keep stores the original ---")
        start_edit(page, 1, files(1))
        paint(page); done(page)
        q = dialog(page)
        check("one photo: the question is 'Keep the original too?' with Keep and Delete, and no tick box", q == {"text": "Keep the original too?", "yes": "Keep", "no": "Delete", "tick": None}, q)
        page.click("#dialog-yes")
        wait_photos(page, 1, 1)
        n = photos(page, 1)[0]
        check("Keep: the original is stored in the same record and the note says kept", kept(n) and rec(page, n["id"])["keys"] == ["full", "id", "orig", "thumb"] and rec(page, n["id"])["origType"] == "image/jpeg", (n, rec(page, n["id"])))
        check("Keep: the stored original is unedited, the full picture is painted, the thumbnail is made from the painted one",
              near(pixel(page, n["id"], "orig", .25, .5), (200, 40, 40)) and dark(pixel(page, n["id"], "full", .25, .5)) and dark(pixel(page, n["id"], "thumb", .25, .5)))
        keep_id = n["id"]

        print("\n--- 2. Delete stores no original and no flag ---")
        start_edit(page, 1, files(1))
        paint(page); done(page); dialog(page)
        page.click("#dialog-no")
        wait_photos(page, 1, 2)
        n = photos(page, 1)[1]
        check("Delete: no original in the record and no kept flag", "kept" not in n and rec(page, n["id"])["keys"] == ["full", "id", "thumb"], (n, rec(page, n["id"])))
        check("Delete: the full picture and the thumbnail are still the painted picture", dark(pixel(page, n["id"], "full", .25, .5)) and dark(pixel(page, n["id"], "thumb", .25, .5)) and near(pixel(page, n["id"], "full", .75, .5), (40, 40, 200)))
        delete_id = n["id"]
        check("the question is gone and the editor is closed", not dialog_open(page) and page.evaluate("!PhotoEditor.isOpen()"))

        print("\n--- 3. Do this for the rest (Delete), and unpainted photos are not asked ---")
        start_edit(page, 1, files(4, "r"))
        paint(page); done(page)
        q = dialog(page)
        check("with more photos to come the tick box 'Do this for the rest' is shown", q["tick"] is not None and "Do this for the rest" in q["tick"], q)
        page.check("#dialog-pick .dialog-tick input")
        page.click("#dialog-no")
        next_photo(page, "2 of 4")
        done(page)   # nothing painted: asks nothing
        next_photo(page, "3 of 4")
        check("a photo with nothing painted asks nothing", not dialog_open(page))
        paint(page); done(page)
        next_photo(page, "4 of 4")
        check("the next painted photo is not asked: Delete was applied to it", not dialog_open(page))
        paint(page); done(page)
        wait_photos(page, 1, 6)
        a, b, c, d = photos(page, 1)[2:]
        check("none of the four has an original or a flag", all("kept" not in x and not has_orig(page, x) for x in (a, b, c, d)), [rec(page, x["id"]) for x in (a, b, c, d)])
        check("the painted ones are painted, the unpainted one is as picked", dark(pixel(page, a["id"], "full", .25, .5)) and near(pixel(page, b["id"], "full", .25, .5), (200, 40, 40)) and dark(pixel(page, c["id"], "full", .25, .5)))

        print("\n--- 4. Do this for the rest (Keep); the last photo has no tick box ---")
        start_edit(page, 1, files(3, "k"))
        paint(page); done(page); dialog(page)
        page.check("#dialog-pick .dialog-tick input")
        page.click("#dialog-yes")
        next_photo(page, "2 of 3")
        skip(page)   # Skip saves it unedited and asks nothing
        next_photo(page, "3 of 3")
        paint(page); done(page)
        wait_photos(page, 1, 9)
        a, b, c = photos(page, 1)[6:]
        check("the later painted photo is kept without being asked, the skipped one is stored as normal", kept(a) and has_orig(page, a) and "kept" not in b and not has_orig(page, b) and kept(c) and has_orig(page, c) and not dialog_open(page), [rec(page, x["id"]) for x in (a, b, c)])
        start_edit(page, 1, files(2, "t"))
        skip(page); next_photo(page, "2 of 2")
        paint(page); done(page)
        q = dialog(page)
        check("on the last photo of a pick there is no tick box", q["tick"] is None and q["yes"] == "Keep", q)
        page.click("#dialog-yes")
        wait_photos(page, 1, 11)

        print("\n--- 5. Closing the question counts as Keep ---")
        count = 11
        for how in ["Escape", "Back"]:
            start_edit(page, 1, files(1, how))
            paint(page); done(page); dialog(page)
            if how == "Escape": page.keyboard.press("Escape")
            else: page.go_back()
            count += 1
            wait_photos(page, 1, count)
            n = photos(page, 1)[-1]
            check(f"{how}: the photo is saved with its original and the kept flag, edited", kept(n) and has_orig(page, n) and dark(pixel(page, n["id"], "full", .25, .5)) and not dialog_open(page), (n, rec(page, n["id"])))

        print("\n--- 6. Kept original, a track-each-model unit and a cover through a full backup with photos ---")
        open_unit_details(page, '#view-units li.unit[data-id="2"]')
        page.locator('#view-units :is(li.unit, .unit-side-card)[data-id="2"] select[aria-label="Which model is in the photo?"]').first.select_option("1")
        start_edit(page, 2, files(1, "m"))
        paint(page); done(page); dialog(page); page.click("#dialog-yes")
        wait_photos(page, 2, 1)
        page.evaluate("(id) => setCoverPhoto(models.find(m => m.id === 1), id)", keep_id)
        before1 = photos(page, 1); before2 = photos(page, 2)
        cover = page.evaluate("models.find(m => m.id === 1).coverPhoto")
        check("a model-by-model photo keeps its model number and that model's own stage, with the flag", before2[0].get("model") == 1 and before2[0]["stage"] == 2 and kept(before2[0]) and cover == keep_id, before2[0])
        text = page.evaluate("async () => await (await buildFullBackup()).blob.text()")
        path = os.path.join(tempfile.mkdtemp(), "full.json"); open(path, "w").write(text)
        page.evaluate("async () => { await photoStore('readwrite', s => s.clear()); }")
        page.set_input_files("#restore-file", path)
        dialog_up(page); page.click("#dialog-yes")
        page.wait_for_function("() => models.length === 2 && (models.find(m => m.id === 1).photos || []).length > 0", timeout=8000)
        page.wait_for_timeout(700)
        after1, after2 = photos(page, 1), photos(page, 2)
        check("after restore the kept original is back (as a picture) and the flag stays", rec(page, keep_id)["keys"] == ["full", "id", "orig", "thumb"] and near(pixel(page, keep_id, "orig", .25, .5), (200, 40, 40)) and kept(next(x for x in after1 if x["id"] == keep_id)), rec(page, keep_id))
        check("a photo whose original was deleted restores as before: no original, no flag", rec(page, delete_id)["keys"] == ["full", "id", "thumb"] and "kept" not in next(x for x in after1 if x["id"] == delete_id))
        check("date, stage, model number and cover are all unchanged", after1 == before1 and after2 == before2 and page.evaluate("models.find(m => m.id === 1).coverPhoto") == cover, (after2, before2))

        print("\n--- 7. Layout of the question: 390 and 360 px, dark and light ---")
        for appearance in ["dark", "light"]:
            for width in [390, 360]:
                page.set_viewport_size({"width": width, "height": 800})
                seed(page, appearance)
                start_edit(page, 1, files(2, "l"))
                paint(page); done(page); dialog(page)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True)
                    page.wait_for_timeout(700)
                    page.screenshot(path=os.path.join(SHOTS, f"pe1d-question-{width}-{appearance}.png"))
                small = page.evaluate("""() => [...document.querySelectorAll('#dialog-yes, #dialog-no, #dialog-pick .dialog-tick')].filter(e => { const r = e.getBoundingClientRect(); return r.height < 43.5 || r.width < 43.5; }).map(e => e.id || e.className)""")
                inside = page.evaluate("""() => { const b = document.getElementById('dialog').getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight; }""")
                check(f"{width} px {appearance}: Keep, Delete and the tick row are 44 px or more, the box fits, nothing scrolls sideways",
                      not small and inside and page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (small, inside))
                page.click("#dialog-yes")   # Keep, and the second photo is next
                next_photo(page, "2 of 2")
                skip(page)
                wait_photos(page, 1, 2)

        check("no page errors, console errors or browser pop-ups", not errors, errors[:3])
        browser.close()
    bad = results.count(False)
    print(f"\n{len(results) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)

main()
