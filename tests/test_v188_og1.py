"""v188 tests (chunk OG1): the link preview picture and its tags.
New behaviour only. Run with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, re
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, ".."))
results = []
def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))

html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
def meta(attr, key):
    m = re.search(r'<meta %s="%s" content="([^"]*)"' % (attr, re.escape(key)), html)
    return m.group(1) if m else None

check("og:image points at the preview picture", meta("property", "og:image") == "https://minifolio.app/og-image.png")
check("og:image:width is 1200", meta("property", "og:image:width") == "1200")
check("og:image:height is 630", meta("property", "og:image:height") == "630")
check("og:image:alt is there", bool(meta("property", "og:image:alt")))
check("twitter:card is summary_large_image", meta("name", "twitter:card") == "summary_large_image")

path = os.path.join(ROOT, "og-image.png")
img = Image.open(path)
check("og-image.png is a 1200 x 630 PNG", img.format == "PNG" and img.size == (1200, 630), (img.format, img.size))
size = os.path.getsize(path)
check("og-image.png is under 300 KB", size < 300 * 1024, size)

print(f"\n{sum(results)}/{len(results)} passed")
raise SystemExit(0 if all(results) else 1)
