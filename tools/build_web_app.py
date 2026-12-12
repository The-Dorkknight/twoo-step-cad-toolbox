# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
build_web_app — packs the converter for the browser page (docs/app/) into docs/app/tostep.zip.

What goes in: the core, the plug-ins offered in the browser (all but hardpoint) without their desktop-only parts (bin/, ui/), web_entry.py, and
the small rtree stand-in (shims/). What stays out: the web server, CAD front ends and the other plug-ins
(they need processes a browser tab does not have; hardpoint is a proof of concept kept for the desktop). Run it before each release:

    python3 tools/build_web_app.py            (pack)
    python3 tools/build_web_app.py --check    (exit 1 when the packed zip is stale; CI runs this)
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "docs", "app")
SKIP_DIRS = {"__pycache__", "bin", "ui"}
WEB_TOOLS = ("mesh2step", "jetwash", "cad2step", "image2step", "scad2step")     # the same list as docs/app/web_entry.py; hardpoint stays desktop-only


def files():
    for top in ("tostep/__init__.py", "tostep/version.py", "tostep/plugins/__init__.py"):
        yield os.path.join(ROOT, top), top
    for sub in ("tostep/core",) + tuple("tostep/plugins/" + t for t in WEB_TOOLS):
        for d, dirs, names in os.walk(os.path.join(ROOT, sub)):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for n in names:
                if n.endswith((".py", ".toml")):
                    p = os.path.join(d, n)
                    yield p, os.path.relpath(p, ROOT).replace(os.sep, "/")
    yield os.path.join(APP, "web_entry.py"), "web_entry.py"
    for d, dirs, names in os.walk(os.path.join(APP, "shims")):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for n in names:
            if n.endswith(".py"):
                p = os.path.join(d, n)
                yield p, "shims/" + os.path.relpath(p, os.path.join(APP, "shims")).replace(os.sep, "/")


def build(out=None):
    out = out or os.path.join(APP, "tostep.zip")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, arc in sorted(set(files()), key=lambda t: t[1]):
            z.write(src, arc)
            n += 1
    return out, n


def pages():
    """The tool pages, written from docs/app/common/tool_page.html: {relative path: html}."""
    import json
    tpl = open(os.path.join(APP, "common", "tool_page.html"), encoding="utf-8").read()
    cfg = json.load(open(os.path.join(APP, "tools.json"), encoding="utf-8"))
    return {t["page"] + "index.html": tpl.replace("__ID__", t["id"]).replace("__TITLE__", t["title"]) for t in cfg["tools"]}


def write_pages():
    for rel, html in pages().items():
        p = os.path.join(APP, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(html)


def wheel_index():
    """docs/app/wheels/index.json: {module name: wheel file} for the optional browser wheels CI built (the page reads it)."""
    import json
    import re
    d = os.path.join(APP, "wheels")
    os.makedirs(d, exist_ok=True)
    idx = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".whl") and "wasm32" in f:
            idx[re.split(r"-\d", f, 1)[0].lower().replace("-", "_")] = f
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(idx, fh, indent=1)
    return idx


def check():
    """True when docs/app/tostep.zip and the tool pages are exactly as they would be built now (line endings ignored: a Windows checkout may differ)."""
    path = os.path.join(APP, "tostep.zip")
    if not os.path.exists(path):
        return False
    z = zipfile.ZipFile(path)
    want = {arc: src for src, arc in files()}
    if sorted(z.namelist()) != sorted(want):
        return False
    norm = lambda b: b.replace(b"\r\n", b"\n")
    for rel, html in pages().items():
        p = os.path.join(APP, rel)
        if not os.path.exists(p) or norm(open(p, "rb").read()) != norm(html.encode("utf-8")):
            return False
    return all(norm(z.read(arc)) == norm(open(src, "rb").read()) for arc, src in want.items())


if __name__ == "__main__":
    if "--wheel-index" in sys.argv:
        print(wheel_index())
        sys.exit(0)
    if "--check" in sys.argv:
        ok = check()
        print("docs/app is up to date" if ok else "docs/app/tostep.zip is stale: run python3 tools/build_web_app.py")
        sys.exit(0 if ok else 1)
    write_pages()
    o, n = build()
    print("%s: %d files, %.0f KB" % (o, n, os.path.getsize(o) / 1024))
