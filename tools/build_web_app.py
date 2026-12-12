# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
build_web_app — packs the converter for the browser page (docs/app/) into docs/app/tostep.zip.

What goes in: the core, the mesh2step plug-in without its desktop-only parts (bin/, ui/), web_entry.py, and
the small rtree stand-in (shims/). What stays out: the web server, CAD front ends and the other plug-ins
(they need processes or programs a browser tab does not have). Run it before each release:

    python3 tools/build_web_app.py            (pack)
    python3 tools/build_web_app.py --check    (exit 1 when the packed zip is stale; CI runs this)
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "docs", "app")
SKIP_DIRS = {"__pycache__", "bin", "ui"}


def files():
    for top in ("tostep/__init__.py", "tostep/version.py", "tostep/plugins/__init__.py"):
        yield os.path.join(ROOT, top), top
    for sub in ("tostep/core", "tostep/plugins/mesh2step"):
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


def check():
    """True when docs/app/tostep.zip holds the files exactly as they are now (line endings ignored: a Windows checkout may differ)."""
    path = os.path.join(APP, "tostep.zip")
    if not os.path.exists(path):
        return False
    z = zipfile.ZipFile(path)
    want = {arc: src for src, arc in files()}
    if sorted(z.namelist()) != sorted(want):
        return False
    norm = lambda b: b.replace(b"\r\n", b"\n")
    return all(norm(z.read(arc)) == norm(open(src, "rb").read()) for arc, src in want.items())


if __name__ == "__main__":
    if "--check" in sys.argv:
        ok = check()
        print("docs/app is up to date" if ok else "docs/app/tostep.zip is stale: run python3 tools/build_web_app.py")
        sys.exit(0 if ok else 1)
    o, n = build()
    print("%s: %d files, %.0f KB" % (o, n, os.path.getsize(o) / 1024))
