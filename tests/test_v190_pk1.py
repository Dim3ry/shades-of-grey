"""PK1 tests for Minifolio (Google Play packaging prep). New behaviour only: manifest id and categories, the Digital Asset Links
file, and the service worker leaving that file alone."""
import os, sys, json, re, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright
import version_helpers as vh
from launch_helpers import app_ready

URL = "http://localhost:" + os.environ.get("SOG_PORT", "8765")
results = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else detail)
    results.append(bool(ok))

man_url = URL + "/manifest.json"
man = json.loads(vh.read("manifest.json"))
check("manifest is valid JSON with the original fields kept", all(k in man for k in ("name", "short_name", "start_url", "scope", "display", "orientation", "theme_color", "background_color", "icons")))
check("id resolves to the same address as start_url", urljoin(man_url, man.get("id", "")) == urljoin(man_url, man["start_url"]) and "id" in man,
      (man.get("id"), man["start_url"]))
check("categories are lifestyle and productivity", man.get("categories") == ["lifestyle", "productivity"], man.get("categories"))
check("description has no game company, product or faction names",
      bool(man.get("description")) and not re.search(r"warhammer|citadel|games workshop|space marine|tone pro", man["description"], re.I), man.get("description"))

# the link file, as the web server sends it
r = urllib.request.urlopen(URL + "/.well-known/assetlinks.json")
body = r.read().decode("utf-8")
check("assetlinks.json answers 200 with a JSON type, no redirect", r.status == 200 and r.geturl().endswith("/.well-known/assetlinks.json") and "json" in r.headers.get("Content-Type", ""), (r.status, r.geturl(), r.headers.get("Content-Type")))
data = json.loads(body)
t = data[0]["target"]
AL1_FP = "48:39:6F:E5:D6:D9:CD:B3:0F:93:81:C4:28:D6:CC:98:4D:A9:A6:DE:7A:7D:96:51:AE:BC:4A:A4:4F:8A:48:43"  # AL1: the real Play app signing fingerprint; the old placeholder must not come back
check("assetlinks.json names the package and holds the real fingerprint, not the placeholder", t["package_name"] == "app.minifolio" and t["namespace"] == "android_app" and t["sha256_cert_fingerprints"] == [AL1_FP] and "REPLACE_WITH" not in body and len(AL1_FP.split(":")) == 32, t)
check("assetlinks.json is not the app page", "<html" not in body.lower())
check("_headers gives it a JSON content type", re.search(r"/\.well-known/assetlinks\.json\s*\n\s+Content-Type:\s*application/json", vh.read("_headers")) is not None)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 800})
    page.goto(URL)
    app_ready(page)
    for _ in range(40):   # wait for the service worker to take over (it only installs on the runner's server)
        if page.evaluate("navigator.serviceWorker.controller !== null"): break
        page.wait_for_timeout(250)
    got = page.evaluate("""async () => {
        const r = await fetch('/.well-known/assetlinks.json');
        const j = await r.json();
        let saved = false;
        for (const k of await caches.keys()) if (await (await caches.open(k)).match('/.well-known/assetlinks.json')) saved = true;
        return {ok: r.ok, pkg: j[0].target.package_name, saved};
    }""")
    check("from the app the file is fetched as JSON and never saved offline", got["ok"] and got["pkg"] == "app.minifolio" and not got["saved"], got)
    browser.close()

print(f"{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
