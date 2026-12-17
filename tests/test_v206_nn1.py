"""NN1: nicknames for individually tracked models. A pencil next to "Model N" opens a small question (Save / Cancel, Enter, Escape); the
nickname (max 30 characters, trimmed) shows in the unit card, the photo viewer and the photo picker; empty goes back to Model N.
Photos and stages stay on the model number. Nicknames travel in a backup, an old backup restores unchanged, markup stays plain text.
Set SOG_SHOTS to a folder to also save screenshots (nothing is written otherwise)."""
import json, os, sys, tempfile
from playwright.sync_api import sync_playwright
from launch_helpers import app_ready, leave_launch
from common import open_unit_details

PORT = os.environ.get("SOG_PORT", "8765")
URL = f"http://localhost:{PORT}/index.html"
SHOTS = os.environ.get("SOG_SHOTS")
results, errors = [], []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

STAGES = ["Unassembled", "Part assembled", "Assembled", "Primed", "Part painted", "Tabletop ready", "Needs touch-ups", "Display ready"]
UNITS = [{"id": 1, "name": "Intercessors", "hobby": "40K", "faction": "Ultramarines", "stage": 1, "count": 3, "each": True, "stages": [1, 3, 5]}]
CARD = '#view-units li.unit[data-id="1"]'

def seed(page, units=UNITS, appearance="dark"):
    # units=[] leaves the card out (used before a restore)
    page.goto(URL)
    page.evaluate("""async ([u, s]) => { localStorage.clear();
        localStorage.setItem('mini-tracker-models', JSON.stringify(u));
        localStorage.setItem('shades-of-grey-settings', JSON.stringify(s));
        await new Promise(done => { const r = indexedDB.deleteDatabase('shades-of-grey-photos'); r.onsuccess = r.onerror = r.onblocked = () => done(); }); }""",
                  [units, {"palette": "ice", "tab": "units", "stages": STAGES, "doneFrom": 5, "examplesChecked": True, "appearance": appearance}])
    page.reload()
    app_ready(page)
    leave_launch(page)
    if units: open_unit_details(page, CARD)

def labels(page):
    return page.evaluate("() => [...document.querySelectorAll('#view-units li.unit[data-id=\"1\"] .each-label')].map(e => e.textContent)")

def nicks(page):
    return page.evaluate("() => models.find(m => m.id === 1).modelNicknames || null")

def rename(page, row, text, how="save"):
    page.click(f'{CARD} .each-row:nth-child({row}) .each-rename')
    page.wait_for_selector("#dialog-input", state="visible")
    page.fill("#dialog-input", text)
    if how == "save": page.click("#dialog-yes")
    elif how == "enter": page.press("#dialog-input", "Enter")
    elif how == "escape": page.press("#dialog-input", "Escape")
    elif how == "cancel": page.click("#dialog-no")
    page.wait_for_selector("#dialog-input", state="hidden")
    page.wait_for_timeout(150)

def add_photo(page, model_index, stage):
    return page.evaluate("""async ([mi, stage]) => {
        const cv = document.createElement('canvas'); cv.width = 200; cv.height = 150; const x = cv.getContext('2d'); x.fillStyle = '#3366aa'; x.fillRect(0, 0, 200, 150);
        const blob = await new Promise(r => cv.toBlob(r, 'image/jpeg', .9)); const id = newPhotoId();
        await putPhotoWithOrig(id, blob, blob, undefined);
        const m = models.find(m => m.id === 1); m.photos = [...(m.photos || []), { id, date: '2026-10-01', stage, model: mi }]; render(); return id; }""", [model_index, stage])

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", accept_downloads=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("dialog", lambda d: (errors.append("browser pop-up: " + d.message), d.dismiss()))
        seed(page)

        print("\n--- 1. Rename, clear, limit, cancel ---")
        check("models start as Model 1, 2, 3 and each has a pencil called Rename model",
              labels(page) == ["Model 1", "Model 2", "Model 3"] and
              page.evaluate("() => [...document.querySelectorAll('#view-units li.unit[data-id=\"1\"] .each-rename')].every(b => b.getAttribute('aria-label') === 'Rename model')"))
        rename(page, 2, "  Sergeant  ")
        check("Save: the nickname is trimmed and shown, the others stay Model N", labels(page) == ["Model 1", "Sergeant", "Model 3"] and nicks(page) == ["", "Sergeant"], (labels(page), nicks(page)))
        check("the pencil's accessible name stays 'Rename model'", page.get_attribute(f'{CARD} .each-row:nth-child(2) .each-rename', "aria-label") == "Rename model")
        rename(page, 3, "Heavy weapons", "enter")
        check("Enter confirms", labels(page)[2] == "Heavy weapons", labels(page))
        rename(page, 2, "Changed", "escape")
        check("Escape leaves it as it was", labels(page)[1] == "Sergeant", labels(page))
        rename(page, 2, "Changed", "cancel")
        check("Cancel leaves it as it was", labels(page)[1] == "Sergeant", labels(page))
        page.click(f'{CARD} .each-row:nth-child(1) .each-rename')
        page.wait_for_selector("#dialog-input", state="visible")
        check("the typing box stops at 30 characters", page.get_attribute("#dialog-input", "maxlength") == "30")
        page.press("#dialog-input", "Escape")
        page.wait_for_selector("#dialog-input", state="hidden")
        rename(page, 1, "x" * 45)
        check("a longer nickname is cut to 30 characters", labels(page)[0] == "x" * 30, labels(page))
        rename(page, 1, "   ")
        check("an empty nickname goes back to Model 1", labels(page)[0] == "Model 1" and nicks(page) == ["", "Sergeant", "Heavy weapons"], (labels(page), nicks(page)))
        page.reload(); app_ready(page); leave_launch(page); open_unit_details(page, CARD)
        check("nicknames are still there after the app is closed and opened again", nicks(page) == ["", "Sergeant", "Heavy weapons"] and labels(page)[1] == "Sergeant", (labels(page), nicks(page)))
        stages_before = page.evaluate("() => models.find(m => m.id === 1).stages")
        check("stages did not change", stages_before == [1, 3, 5], stages_before)

        print("\n--- 2. Photos and progress stay on the model number ---")
        a = add_photo(page, 1, 3)       # Model 2 (Sergeant)
        b = add_photo(page, 2, 5)       # Model 3
        rename(page, 2, "Sarge")
        rename(page, 3, "")
        ph = page.evaluate("() => models.find(m => m.id === 1).photos.map(p => [p.model, p.stage])")
        check("renaming did not move a photo", ph == [[1, 3], [2, 5]], ph)
        check("the unit card caption shows the nickname", page.evaluate("() => document.body.innerText.includes('Sarge')") and
              "Sarge" in page.evaluate("() => [...document.querySelectorAll('#view-units li.unit[data-id=\"1\"] .photo-caption small')].map(e => e.textContent).join('|')"))
        which = page.evaluate("() => [...document.querySelectorAll('#view-units li.unit[data-id=\"1\"] select[aria-label=\"Which model is in the photo?\"] option')].map(o => o.textContent)")
        check("the 'which model' list uses nicknames and Model N", which[2] == "Sarge (Primed)" and which[3].startswith("Model 3 ("), which)
        page.evaluate("(id) => openLightbox(1, id)", a)
        page.wait_for_selector("#viewer-body .panel-buttons", state="visible")
        view = page.evaluate("() => [document.getElementById('viewer-body').innerText, [...document.querySelectorAll('#viewer-body select option')].map(o => o.textContent), document.querySelector('.viewer-stage img').alt]")
        check("the photo viewer caption and its Which model? list show the nickname", "Sarge" in view[0] and "Sarge" in view[1] and "Sarge" in view[2], view)
        check("the viewer's selected model is still model 2 of the unit", page.evaluate("() => { const s = [...document.querySelectorAll('#viewer-body select')].find(x => [...x.options].some(o => o.textContent === 'Whole unit')); return s.value; }") == "1")

        page.click("#viewer-close")
        page.wait_for_selector("#viewer", state="hidden")
        print("\n--- 3. Backup round trip, old backup, markup, shrinking ---")
        rename(page, 1, "<b>Boss</b> <img src=x onerror=alert(1)>")
        txt = page.inner_text(f'{CARD} .each-row:nth-child(1) .each-label')
        check("markup in a nickname is shown as plain text", txt == "<b>Boss</b> <img src=x onerror=alert(1)>"[:30].strip() and
              page.evaluate("() => !document.querySelector('#view-units li.unit[data-id=\"1\"] .each-label b, #view-units li.unit[data-id=\"1\"] .each-label img')"), txt)
        page.keyboard.press("Escape")
        data = page.evaluate("() => JSON.parse(JSON.stringify(backupData()))")
        check("a backup carries the nicknames", data["models"][0]["modelNicknames"][1] == "Sarge", data["models"][0].get("modelNicknames"))
        data["models"][0]["modelNicknames"] = ["Okay", 7, "y" * 80, "gone", "<i>x</i>\n\u0007"]
        path = os.path.join(tempfile.mkdtemp(), "backup.json")
        json.dump(data, open(path, "w"))
        seed(page, units=[])
        page.set_input_files("#restore-file", path)
        page.wait_for_selector("#dialog-yes", state="visible", timeout=6000) if page.is_visible("#dialog-yes") else page.wait_for_timeout(500)
        if page.is_visible("#dialog-yes"): page.click("#dialog-yes")
        page.wait_for_function("() => models.length === 1", timeout=6000)
        got = nicks(page)
        check("restore keeps nicknames, checked: not text becomes empty, 30 characters at most, extras beyond the models dropped, control characters out",
              got == ["Okay", "", "y" * 30] and len(got) == 3, got)
        old = [{"id": 1, "name": "Old unit", "hobby": "40K", "faction": "X", "stage": 1, "count": 2, "each": True, "stages": [1, 2]},
               {"id": 2, "name": "Batch", "hobby": "40K", "faction": "X", "stage": 1, "count": 2, "modelNicknames": ["Ghost"]}]
        data["models"] = old
        json.dump(data, open(path, "w"))
        seed(page, units=[])
        page.set_input_files("#restore-file", path)
        page.wait_for_timeout(500)
        if page.is_visible("#dialog-yes"): page.click("#dialog-yes")
        page.wait_for_function("() => models.length === 2", timeout=6000)
        keep = page.evaluate("() => models.map(m => [m.id, m.each || false, m.stages || null, m.modelNicknames || null])")
        check("an old backup (no nicknames) restores unchanged; a batch unit keeps no nicknames", keep == [[1, True, [1, 2], None], [2, False, None, None]], keep)
        seed(page)
        rename(page, 3, "Last")
        page.evaluate("() => { const m = models.find(m => m.id === 1); m.count = 2; resizeEach(m); render(); }")
        check("dropping a model drops its nickname", nicks(page) is None, nicks(page))
        page.evaluate("() => { const m = models.find(m => m.id === 1); setEach(m, false); }")
        page.wait_for_selector("#dialog-yes", state="visible")   # the models are at different stages, so it asks first
        page.click("#dialog-yes")
        page.wait_for_timeout(300)
        check("tracking as a batch clears nicknames", nicks(page) is None and page.evaluate("() => !models.find(m => m.id === 1).each"))

        print("\n--- 4. Phone sizes and no errors ---")
        for appearance in ["dark", "light"]:
            for width in [390, 360]:
                page.set_viewport_size({"width": width, "height": 844})
                seed(page, appearance=appearance)
                rename(page, 1, "Sergeant major long name")
                m = page.evaluate("""() => { const b = document.querySelector('#view-units li.unit[data-id="1"] .each-rename');
                    const a = getComputedStyle(b, '::after'); const r = b.getBoundingClientRect();
                    const row = document.querySelector('#view-units li.unit[data-id="1"] .each-row').getBoundingClientRect();
                    return { w: parseFloat(a.width), h: parseFloat(a.height), inside: r.left >= row.left && r.right <= row.right,
                             side: document.documentElement.scrollWidth <= window.innerWidth }; }""")
                check(f"{appearance} {width}: the pencil's tap area is 44 x 44 px, it is inside the row, nothing scrolls sideways",
                      m["w"] >= 44 and m["h"] >= 44 and m["inside"] and m["side"], m)
                if SHOTS:
                    page.screenshot(path=os.path.join(SHOTS, f"nn1-{appearance}-{width}.png"))
        check("no console errors or pop-ups", not errors, errors)
        browser.close()
    failed = results.count(False)
    print(f"\n{len(results) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)

main()
