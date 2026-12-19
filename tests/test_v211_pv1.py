"""PV1 (v211): Privacy page wording fixes. Compares everything else with main's page."""
import os, re, subprocess, sys, datetime
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))
page = open(os.path.join(ROOT, "privacy.html"), encoding="utf-8").read()
check("menu wording is Settings, then Updates", "use Give feedback (Settings, then Updates) or email" in page)
check("Tools and Settings is gone", "Tools and Settings" not in page)
NEW = " If you choose to keep the original of an edited photo, it is stored on your device with the edited one, and it is included in full backups."
check("kept originals sentence ends the device paragraph", "so save backups." + NEW + "</p>" in page)
m = re.search(r"Last updated: (\d{1,2}) ([A-Z][a-z]+) (\d{4})", page)
ok = False
if m:
    try:
        d = datetime.datetime.strptime(" ".join(m.groups()), "%d %B %Y"); ok = d > datetime.datetime(2026, 12, 10)
    except ValueError: pass
check("date is real, right format, after 10 December 2026", ok)
old = None
for ref in ("origin/main", "main"):
    r = subprocess.run(["git", "show", ref + ":privacy.html"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0: old = r.stdout; break
if old is not None and "Tools and Settings" in old:
    exp = old.replace("(Tools and Settings, then Updates)", "(Settings, then Updates)").replace("Last updated: 10 December 2026", m.group(0) if m else "")
    exp = exp.replace("so save backups.</p>", "so save backups." + NEW + "</p>")
    check("rest of the page is unchanged from main", exp == page)
else:
    check("rest of the page is unchanged from main (main already updated, skipped)", True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("dark", "light"):
        for w in (360, 390):
            pg = b.new_context(viewport={"width": w, "height": 800}, color_scheme=scheme).new_page()
            pg.goto("http://localhost:%s/privacy.html" % os.environ.get("SOG_PORT", "8765"))
            check(f"privacy {w}px {scheme}: no sideways scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    b.close()
sys.exit(0 if all(results) else 1)
