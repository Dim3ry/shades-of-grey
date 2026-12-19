# PE1a (v200): a photo's record can carry an optional kept original (orig); notes carry an optional kept flag. Plumbing only, nothing new on screen.
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed = []
errors = []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

JPEG = "data:image/jpeg;base64,/9j/4AAQSkZJRg=="
SVG = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnLz4="
HTML = "data:text/html;base64,PGI+aGk8L2I+"
UNIT = {"id": 1, "name": "Captain", "hobby": "40K", "faction": "Ultramarines", "stage": 2, "count": 1}

# FL1: tourAsked stops the "Show me around?" card. A brand-new start shows it once the loading ring ends, which on a slow run was after the test
# had opened its first restore question: the card sat on top of the Yes button and the click timed out. This file is not about the tour.
def seed_script():
    return "(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear(); localStorage.setItem('shades-of-grey-settings', JSON.stringify({tab:'settings', examplesChecked:true, recipeExamplesChecked:true, tourAsked:true})); sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();"

def restore(page, path):
    page.set_input_files("#restore-file", path)
    page.wait_for_selector("#dialog-yes", state="visible", timeout=4000)
    page.click("#dialog-yes")
    page.wait_for_timeout(700)

def rec(page, id):
    return page.evaluate("""async (id) => { const r = await getPhoto(id); return r ? { has: true, orig: !!r.orig, origSize: r.orig ? r.orig.size : 0, origType: r.orig ? r.orig.type : "", keys: Object.keys(r).sort() } : { has: false }; }""", id)

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 390, "height": 800}, service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.add_init_script(seed_script())
    page.goto(URL)
    page.wait_for_function("() => window.minifolioStarted === true")
    page.wait_for_timeout(400)
    page.evaluate("async () => { await photoStore('readwrite', s => s.clear()); }")

    print("\n--- 1. The kept flag on a photo note ---")
    cleaned = page.evaluate("""(u) => cleanModels([{ ...u, photos: [
        { id: "a", date: "2026-01-02", stage: 1, kept: true, extra: "x" },
        { id: "b", kept: "true" }, { id: "c", kept: 1 }, { id: "d", kept: false }, { id: "e", kept: null }, { id: "f", date: "nope", stage: 99, model: 5 }] }])[0].photos""", UNIT)
    by = {n["id"]: n for n in cleaned}
    check("kept stays only when it is exactly true", by["a"].get("kept") is True and all("kept" not in by[i] for i in "bcdef"), cleaned)
    check("a note keeps only its known facts (an odd extra field is dropped, bad ones are tidied as before)",
          by["a"] == {"id": "a", "date": "2026-01-02", "stage": 1, "kept": True} and by["f"] == {"id": "f"}, cleaned)

    print("\n--- 2. A record with orig goes through a full backup with photos and back ---")
    page.evaluate("""async (u) => {
        const blob = (t, ty) => new Blob([t], { type: ty || "image/jpeg" });
        await putPhotoWithOrig("a", blob("full-a"), blob("thumb-a"), blob("original-a-original-a"));
        await putPhoto({ id: "c", full: blob("full-c"), thumb: blob("thumb-c") });
        await putPhoto({ id: "old", full: blob("full-o"), thumb: blob("thumb-o") });
        models = cleanModels([{ ...u, photos: [{ id: "a", date: "2026-01-02", stage: 1, kept: true }, { id: "c", date: "2026-01-03", stage: 2, kept: true }, { id: "old", date: "2026-01-04", stage: 2 }] }]);
        save(); }""", UNIT)
    check("the helper saves orig inside the same record, and a record without one stays {id, full, thumb}",
          rec(page, "a")["keys"] == ["full", "id", "orig", "thumb"] and rec(page, "old")["keys"] == ["full", "id", "thumb"], [rec(page, "a"), rec(page, "old")])
    text = page.evaluate("async () => await (await buildFullBackup()).blob.text()")
    files = json.loads(text)["photoFiles"]
    check("the backup writes orig next to full and thumb for a photo that has one, and nothing extra for one that does not",
          set(files["a"]) == {"full", "thumb", "orig"} and files["a"]["orig"].startswith("data:image/jpeg;base64,") and set(files["old"]) == {"full", "thumb"}, {k: list(v) for k, v in files.items()})
    tmp = tempfile.mkdtemp()
    full_path = os.path.join(tmp, "full.json"); open(full_path, "w").write(text)
    page.evaluate("async () => { await photoStore('readwrite', s => s.clear()); models = []; save(); }")
    restore(page, full_path)
    ra = rec(page, "a")
    check("restoring brings the original back, same size and type", ra["has"] and ra["orig"] and ra["origSize"] == 21 and ra["origType"] == "image/jpeg", ra)
    notes = {n["id"]: n for n in page.evaluate("() => models[0].photos")}
    check("the kept flag stays on a photo that has its original", notes["a"].get("kept") is True, notes)
    check("the kept flag is cleared when the backup carried no original", "kept" not in notes["c"] and not rec(page, "c")["orig"], notes)

    print("\n--- 3. An old backup, and a backup with a non-image original ---")
    old_unit = {**UNIT, "photos": [{"id": "o1", "date": "2026-02-01", "stage": 2}]}
    old_path = os.path.join(tmp, "old.json")
    json.dump({"models": [old_unit], "photoFiles": {"o1": {"full": JPEG, "thumb": JPEG}}}, open(old_path, "w"))
    restore(page, old_path)
    check("an old backup with no new fields restores exactly as before", rec(page, "o1")["keys"] == ["full", "id", "thumb"]
          and page.evaluate("() => models[0].photos") == [{"id": "o1", "date": "2026-02-01", "stage": 2}], [rec(page, "o1"), page.evaluate("() => models[0].photos")])
    bad_unit = {**UNIT, "photos": [{"id": "s1", "stage": 1, "kept": True}, {"id": "s2", "stage": 1, "kept": True}, {"id": "s3", "stage": 1, "kept": True}]}
    bad_path = os.path.join(tmp, "bad.json")
    json.dump({"models": [bad_unit], "photoFiles": {"s1": {"full": JPEG, "thumb": JPEG, "orig": SVG}, "s2": {"full": JPEG, "thumb": JPEG, "orig": HTML},
               "s3": {"full": JPEG, "thumb": JPEG, "orig": 5}}}, open(bad_path, "w"))
    restore(page, bad_path)
    check("an original that is not a JPEG, PNG or WebP picture is refused (the photo itself still restores)",
          all(rec(page, i)["has"] and not rec(page, i)["orig"] for i in ("s1", "s2", "s3")), [rec(page, i) for i in ("s1", "s2", "s3")])
    check("…and their kept flags are cleared", all("kept" not in n for n in page.evaluate("() => models[0].photos")), page.evaluate("() => models[0].photos"))
    png_path = os.path.join(tmp, "png.json")
    json.dump({"models": [{**UNIT, "photos": [{"id": "g1", "kept": True}]}], "photoFiles": {"g1": {"full": JPEG, "thumb": JPEG, "orig": "data:image/png;base64,iVBORw0KGgo="}}}, open(png_path, "w"))
    restore(page, png_path)
    check("a PNG original is accepted (same rule as the other pictures)", rec(page, "g1")["orig"] and page.evaluate("() => models[0].photos[0].kept") is True)

    print("\n--- 4. Settings storage and Clean up photo storage ---")
    page.evaluate("""async (u) => {
        const blob = (t) => new Blob([t], { type: "image/jpeg" });
        await photoStore('readwrite', s => s.clear());
        await putPhotoWithOrig("k1", blob("12345"), blob("123"), blob("1234567890"));
        await putPhotoWithOrig("spare", blob("12345"), blob("123"), blob("1234567890"));
        models = cleanModels([{ ...u, photos: [{ id: "k1", kept: true }] }]); save(); }""", UNIT)
    r = page.evaluate("async () => { const r = await photoStoreReport(); return { count: r.count, bytes: r.bytes, orphans: r.orphans, orphanBytes: r.orphanBytes }; }")
    check("Settings storage counts the original (5 + 3 + 10 = 18 bytes for the kept photo, and its spare twin the same)",
          r["count"] == 1 and r["bytes"] == 18 and r["orphans"] == ["spare"] and r["orphanBytes"] == 18, r)
    page.evaluate("async () => { await renderPhotoSummary(); }")
    page.evaluate("() => document.getElementById('clean-photos').click()")
    page.wait_for_selector("#dialog-yes", state="visible", timeout=3000)
    page.click("#dialog-yes")
    page.wait_for_timeout(500)
    check("Clean up removes the spare photo (with its original) and leaves the in-use photo's original alone",
          not rec(page, "spare")["has"] and rec(page, "k1")["orig"] and page.evaluate("async () => (await photoStoreReport()).orphans.length") == 0, [rec(page, "spare"), rec(page, "k1")])

    print("\n--- 5. Deleting a photo takes its original with it (and Undo keeps it) ---")
    page.evaluate("""async (u) => {
        const blob = (t) => new Blob([t], { type: "image/jpeg" });
        await putPhotoWithOrig("d1", blob("f"), blob("t"), blob("o1"));
        await putPhotoWithOrig("d2", blob("f"), blob("t"), blob("o2"));
        models = cleanModels([{ ...u, photos: [{ id: "d1", kept: true }, { id: "d2", kept: true }] }]); save();
        deleteUnitPhoto(models[0], "d1"); }""", UNIT)
    page.wait_for_function("() => !document.getElementById('toast-undo').classList.contains('hidden')")
    page.click("#toast-undo")
    page.evaluate("() => deleteUnitPhoto(models[0], 'd2')")
    page.wait_for_timeout(10900)
    check("after the Undo time, the photo not undone is gone together with its original", not rec(page, "d2")["has"], rec(page, "d2"))
    check("the photo that was undone keeps its original and its flag", rec(page, "d1")["orig"] and page.evaluate("() => models[0].photos.some(p => p.id === 'd1' && p.kept === true)"), rec(page, "d1"))
    page.close()
    b.close()

check("no page errors", not errors, errors[:3])
check("no browser pop-ups", not dialogs, dialogs[:3])
print("\n%d failed" % len(failed) if failed else "\nAll checks passed")
sys.exit(1 if failed else 0)
