"""PE3 (v205): edit a saved photo from the viewer. Edit photo opens on the kept original (empty mask) or, with none, on the current
picture. Done with an original asks nothing and keeps it; without one it asks Keep / Delete. Revert to original and Delete original
have Undo, and the original's file only goes after the Undo time. Id, date, stage and cover stay; pictures refresh (also in a second
window); a backup carries the changes; the buttons fit at 390 and 360 px.
Photos are made inside the page (solid colours): the original is red, an edited picture is blue; the Black out brush makes dark.
Set SOG_SHOTS to a folder to also save screenshots of the viewer there (nothing is written otherwise)."""
import os, sys, tempfile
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
UNITS = [{"id": 1, "name": "Intercessors", "hobby": "40K", "faction": "Ultramarines", "stage": 3, "count": 5}]
RED, BLUE = (200, 40, 40), (40, 40, 200)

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

def make(page, full, orig, date, stage):
    """A saved photo on unit 1: picture colour `full`, a kept original of colour `orig` (or none). Returns its id."""
    return page.evaluate("""async ([full, orig, date, stage]) => {
        const mk = (c) => new Promise(r => { const cv = document.createElement('canvas'); cv.width = 400; cv.height = 300;
            const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 400, 300); cv.toBlob(r, 'image/jpeg', .9); });
        const f = await mk(full), t = await mk(full), o = orig ? await mk(orig) : undefined, id = newPhotoId();
        await putPhotoWithOrig(id, f, t, o);
        const m = models.find(m => m.id === 1), note = { id, date, stage }; if (o) note.kept = true;
        m.photos = [...(m.photos || []), note]; render(); return id; }""",
                         [f"rgb{full}", f"rgb{orig}" if orig else None, date, stage])

def note(page, pid):
    return page.evaluate("(id) => ({ ...models.find(m => m.id === 1).photos.find(p => p.id === id) })", pid)

def rec(page, pid):
    return page.evaluate("async (id) => { const r = await getPhoto(id); return r ? Object.keys(r).sort() : null; }", pid)

def pixel(page, pid, which, fx=.25, fy=.5):
    return page.evaluate("""async ([id, which, fx, fy]) => { const r = await getPhoto(id); const img = await loadImage(r[which]);
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        return Array.from(x.getImageData(Math.floor(fx * img.width), Math.floor(fy * img.height), 1, 1).data).slice(0, 3); }""", [pid, which, fx, fy])

def dark(px): return all(v <= 45 for v in px)
def near(px, rgb, tol=30): return all(abs(a - b) <= tol for a, b in zip(px, rgb))

def view(page, pid):
    page.evaluate("(id) => openLightbox(1, id)", pid)
    page.wait_for_selector("#viewer-body .panel-buttons", state="visible")

def buttons(page):
    return page.evaluate("() => [...document.querySelectorAll('#viewer-body .panel-buttons button')].map(b => b.textContent)")

def editor_open(page):
    page.wait_for_selector(".pe .pe-canvas", state="visible", timeout=8000)
    page.wait_for_timeout(250)

def editor_colour(page):
    return page.evaluate("""() => { const c = document.querySelector('.pe-canvas'); return Array.from(c.getContext('2d').getImageData(Math.floor(c.width * .25), Math.floor(c.height * .5), 1, 1).data).slice(0, 3); }""")

def paint(page):
    b = page.evaluate("() => { const r = document.querySelector('.pe-canvas').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    page.mouse.move(b[0] + b[2] * .1, b[1] + b[3] * .5); page.mouse.down(); page.mouse.move(b[0] + b[2] * .4, b[1] + b[3] * .5, steps=10); page.mouse.up()

def click_view_button(page, text):
    page.click(f"#viewer-body .panel-buttons button:has-text('{text}')")

def edit_and_done(page, painted=True):
    click_view_button(page, "Edit photo")
    editor_open(page)
    if painted: paint(page)
    page.click(".pe button:has-text('Done')")

def question_open(page):
    return page.evaluate("!document.getElementById('dialog-backdrop').classList.contains('hidden')")

def saved(page, pid, n):
    page.wait_for_function("([id, n]) => (models.find(m => m.id === 1).photos.find(p => p.id === id).rev || 0) >= n", arg=[pid, n], timeout=8000)
    page.wait_for_timeout(250)

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("dialog", lambda d: (errors.append("browser pop-up: " + d.message), d.dismiss()))
        seed(page)

        print("\n--- 1. No original: opens on the current picture, asks Keep / Delete ---")
        a = make(page, BLUE, None, "2026-10-01", 2)
        b = make(page, BLUE, RED, "2026-10-05", 4)
        page.evaluate("(id) => { models.find(m => m.id === 1).coverPhoto = id; render(); }", a)
        view(page, a)
        check("a photo with no original shows Edit photo only (no Revert, no Delete original)", buttons(page) == ["☆ Use as cover", "Before / after", "Edit photo", "Delete photo"] or
              ("Edit photo" in buttons(page) and "Revert to original" not in buttons(page) and "Delete original" not in buttons(page)), buttons(page))
        thumb_before = page.evaluate("(id) => thumbUrls.get(id)", a)
        click_view_button(page, "Edit photo"); editor_open(page)
        check("the editor opens on the current picture", near(editor_colour(page), BLUE), editor_colour(page))
        paint(page); page.click(".pe button:has-text('Done')")
        page.wait_for_selector("#dialog-yes", state="visible", timeout=6000)
        q = page.evaluate("() => [document.getElementById('dialog-message').textContent, document.getElementById('dialog-yes').textContent, document.getElementById('dialog-no').textContent]")
        check("Done after painting asks 'Keep the original too?' with Keep and Delete", q == ["Keep the original too?", "Keep", "Delete"], q)
        page.click("#dialog-yes"); saved(page, a, 1)
        n = note(page, a)
        check("Keep: the picture as it was before is stored as the original, the picture is painted, the thumbnail is made from it",
              n.get("kept") is True and rec(page, a) == ["full", "id", "orig", "thumb"] and near(pixel(page, a, "orig"), BLUE) and dark(pixel(page, a, "full")) and dark(pixel(page, a, "thumb")), (n, rec(page, a)))
        check("id, date, stage and cover are unchanged", n["id"] == a and n["date"] == "2026-10-01" and n["stage"] == 2 and page.evaluate("models.find(m => m.id === 1).coverPhoto") == a, n)
        check("the thumbnail address is new and the open viewer shows the new picture on the same photo",
              page.evaluate("(id) => thumbUrls.get(id)", a) != thumb_before and page.evaluate("(id) => viewer.photoId === id && document.querySelector('.viewer-stage img').src === fullUrls.get(id)", a))

        print("\n--- 2. With an original: opens on it, asks nothing, keeps it ---")
        click_view_button(page, "Edit photo"); editor_open(page)
        check("the editor opens on the kept original, not the painted picture", near(editor_colour(page), BLUE) and dark(pixel(page, a, "full")), editor_colour(page))
        paint(page); page.click(".pe button:has-text('Done')")
        saved(page, a, 2)
        check("nothing was asked and the original is still there, unchanged", not question_open(page) and near(pixel(page, a, "orig"), BLUE) and note(page, a).get("kept") is True)
        view(page, b)
        click_view_button(page, "Edit photo"); editor_open(page)
        check("a photo whose original differs from its picture starts from the original (red, not blue)", near(editor_colour(page), RED), editor_colour(page))
        page.click(".pe button:has-text('Skip')"); page.wait_for_timeout(300)
        check("Skip changes nothing", (note(page, b).get("rev") or 0) == 0 and near(pixel(page, b, "full"), BLUE))

        print("\n--- 3. No original and Delete ---")
        c = make(page, BLUE, None, "2026-10-02", 1)
        view(page, c)
        edit_and_done(page)
        page.wait_for_selector("#dialog-yes", state="visible", timeout=6000)
        page.click("#dialog-no"); saved(page, c, 1)
        check("Delete: no original in the record and no kept flag, picture painted", "kept" not in note(page, c) and rec(page, c) == ["full", "id", "thumb"] and dark(pixel(page, c, "full")), (note(page, c), rec(page, c)))
        view(page, c)
        edit_and_done(page, painted=False)
        page.wait_for_timeout(600)
        check("Done with nothing painted asks nothing and changes nothing", not question_open(page) and (note(page, c).get("rev") or 0) == 1)

        print("\n--- 4. Revert to original and Delete original, with Undo ---")
        r1 = make(page, BLUE, RED, "2026-10-06", 3)   # revert, then Undo
        r2 = make(page, BLUE, RED, "2026-10-07", 3)   # revert, kept
        d1 = make(page, BLUE, RED, "2026-10-08", 3)   # delete original, then Undo
        d2 = make(page, BLUE, RED, "2026-10-09", 3)   # delete original, kept
        view(page, r1)
        check("with an original the viewer also shows Revert to original and Delete original", "Revert to original" in buttons(page) and "Delete original" in buttons(page), buttons(page))
        click_view_button(page, "Revert to original")
        page.wait_for_selector("#toast button:has-text('Undo')", timeout=6000)
        check("Revert: the original is the picture, the thumbnail comes from it, the flag is gone, the viewer stays on the photo",
              "kept" not in note(page, r1) and near(pixel(page, r1, "full"), RED) and near(pixel(page, r1, "thumb"), RED) and page.evaluate("(id) => viewer.photoId === id", r1))
        check("the file of the original is still there during the Undo time", "orig" in (rec(page, r1) or []))
        page.click("#toast button:has-text('Undo')"); page.wait_for_timeout(500)
        check("Undo: the edited picture and the original are back, the flag is back",
              note(page, r1).get("kept") is True and near(pixel(page, r1, "full"), BLUE) and near(pixel(page, r1, "orig"), RED) and near(pixel(page, r1, "thumb"), BLUE))
        view(page, d1)
        click_view_button(page, "Delete original")
        page.wait_for_selector("#toast button:has-text('Undo')", timeout=6000)
        check("Delete original: the flag is gone and the picture stays", "kept" not in note(page, d1) and near(pixel(page, d1, "full"), BLUE))
        page.click("#toast button:has-text('Undo')"); page.wait_for_timeout(500)
        check("Undo: the flag is back", note(page, d1).get("kept") is True)
        view(page, r2); click_view_button(page, "Revert to original"); page.wait_for_timeout(300)
        view(page, d2); click_view_button(page, "Delete original"); page.wait_for_timeout(300)
        print("\n--- 4b. A second window follows (done while the Undo time runs out) ---")
        two = ctx.new_page()
        two.on("pageerror", lambda e: errors.append(str(e)))
        two.goto(URL); app_ready(two); leave_launch(two)
        two.wait_for_function("(id) => thumbUrls.has(id)", arg=b, timeout=8000)
        old = two.evaluate("(id) => thumbUrls.get(id)", b)
        page.bring_to_front()
        view(page, b); edit_and_done(page); saved(page, b, 1)
        two.bring_to_front()
        two.wait_for_function("([id, old]) => thumbUrls.has(id) && thumbUrls.get(id) !== old", arg=[b, old], timeout=10000)
        check("the other window reads the replaced picture again (new thumbnail address, same photo)", two.evaluate("(id) => (models[0].photos.find(p => p.id === id).rev || 0)", b) == 1)
        two.close()
        page.bring_to_front()

        for _ in range(45):   # the Undo time is 10 s; wait for the files to go (at most about 13 s)
            if "orig" not in (rec(page, r2) or []) and "orig" not in (rec(page, d2) or []): break
            page.wait_for_timeout(300)
        check("after the Undo time the original's file is gone for the two that were kept as reverted / deleted",
              rec(page, r2) == ["full", "id", "thumb"] and rec(page, d2) == ["full", "id", "thumb"], (rec(page, r2), rec(page, d2)))
        check("the two that were undone still have their original", rec(page, r1) == ["full", "id", "orig", "thumb"] and rec(page, d1) == ["full", "id", "orig", "thumb"])
        check("the reverted photo is the original, the other keeps its edited picture; ids, dates and stages did not move",
              near(pixel(page, r2, "full"), RED) and near(pixel(page, d2, "full"), BLUE) and note(page, r2)["date"] == "2026-10-07" and note(page, d2)["stage"] == 3)

        print("\n--- 5. Storage numbers count originals ---")
        sizes = page.evaluate("""async () => { const all = await photoStore('readonly', s => s.getAll()); const rep = await photoStoreReport();
            return [all.reduce((t, r) => t + r.full.size + r.thumb.size + (r.orig ? r.orig.size : 0), 0), rep.bytes, rep.count, rep.orphans.length]; }""")
        check("Settings' photo storage bytes include every original, and nothing counts as spare", sizes[0] == sizes[1] and sizes[3] == 0, sizes)

        print("\n--- 6. A full backup carries the changes ---")
        before = {i: note(page, i) for i in (a, b, c, r1, r2)}
        text = page.evaluate("async () => await (await buildFullBackup()).blob.text()")
        path = os.path.join(tempfile.mkdtemp(), "full.json"); open(path, "w").write(text)
        page.evaluate("async () => { await photoStore('readwrite', s => s.clear()); }")
        page.set_input_files("#restore-file", path)
        page.wait_for_selector("#dialog-yes", state="visible", timeout=6000); page.click("#dialog-yes")
        page.wait_for_function("() => models.length === 1 && (models[0].photos || []).length === 7", timeout=8000)
        page.wait_for_timeout(800)
        check("after restore: edited pictures, kept originals and reverted pictures are all back, and the notes are the same",
              rec(page, a) == ["full", "id", "orig", "thumb"] and dark(pixel(page, a, "full")) and near(pixel(page, a, "orig"), BLUE)
              and rec(page, r2) == ["full", "id", "thumb"] and near(pixel(page, r2, "full"), RED) and all(note(page, i) == before[i] for i in before), (rec(page, a), rec(page, r2)))

        print("\n--- 8. The viewer's buttons: 390 and 360 px, dark and light ---")
        for appearance in ["dark", "light"]:
            seed(page, appearance)
            e = make(page, BLUE, RED, "2026-10-05", 4); make(page, BLUE, None, "2026-10-06", 4)
            for width in [390, 360]:
                page.set_viewport_size({"width": width, "height": 800})
                view(page, e)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True)
                    page.screenshot(path=os.path.join(SHOTS, f"pe3-viewer-{width}-{appearance}.png"))
                small = page.evaluate("""() => [...document.querySelectorAll('#viewer-body .panel-buttons button')].filter(b => { const r = b.getBoundingClientRect(); return r.height < 43.5; }).map(b => b.textContent)""")
                inside = page.evaluate("() => [...document.querySelectorAll('#viewer-body .panel-buttons button')].every(b => { const r = b.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; })")
                check(f"{width} px {appearance}: six buttons wrap, all 44 px tall or more, none cut off, no sideways scroll",
                      not small and inside and len(buttons(page)) == 6 and page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (small, inside, buttons(page)))

        check("no page errors, console errors or browser pop-ups", not errors, errors[:3])
        browser.close()
    bad = results.count(False)
    print(f"\n{len(results) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)

main()
