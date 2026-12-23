"""KB1: the knowledge-base source files and the app's built data files must agree. No browser and no server.
It copies the app's data files to a temporary folder, rebuilds them there from knowledge-base and compares:
guides, starters, recipes and basing tips by their content (in order), and mentor-data.js byte for byte
(test_v126_mf1 checks the same file, but needs a browser). The real files are never written."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
KB = os.path.join(ROOT, "knowledge-base")
sys.path.insert(0, KB)
import check_knowledge as C

LISTS = {"guides-data.js": ["GUIDE_ENTRIES", "GUIDE_STARTERS"], "detail-recipes.js": ["DETAIL_RECIPES"], "basing-tips.js": ["BASING_TIPS"]}
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else f"  -> {detail}"))


def read(folder, name, const):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        src = C.strip_js_comments(f.read())
    return C.json.loads(C.js_to_json(C.grab_literal(src, const)))


def differing(live, built):
    a, b = {e["key"]: e for e in live}, {e["key"]: e for e in built}
    bad = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return bad[:8] or "same entries in a different order"


def tool(name, *args):
    return subprocess.run([sys.executable, "-I", os.path.join(KB, "tools", name), *args], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    for name in list(LISTS) + ["mentor-tips.js"]:
        shutil.copy(os.path.join(ROOT, name), tmp)
    run = tool("kb_import.py", tmp)
    check("kb_import.py runs on a copy of the data files", run.returncode == 0, (run.stdout + run.stderr)[-300:])
    for name, consts in LISTS.items():
        for const in consts:
            live, built = read(ROOT, name, const), read(tmp, name, const)
            check(f"{name} {const}: knowledge-base rebuilds the app's {len(live)} entries exactly", live == built,
                  live != built and differing(live, built))
    out = os.path.join(tmp, "mentor-data.js")
    run = tool("build_mentor_data.py", "--no-quick", "--out", out)
    same = run.returncode == 0 and open(out, "rb").read() == open(os.path.join(ROOT, "mentor-data.js"), "rb").read()
    check("mentor-data.js is exactly the build of the extras", same, run.stderr[-300:])

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
