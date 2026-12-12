# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
web_entry — what the browser page calls inside Pyodide: one function, convert().

Pyodide has no processes, no real threads and no psutil, so this file says so up front (the converter already
copes with a missing psutil, pyfqmr, segno and mapbox-earcut; rtree is replaced by a small stand-in) and runs the plug-in in this one thread.
The same file is run by tests/test_web_app.py on a normal Python with those modules blocked, which is how the
Python side is checked without a browser.
"""
import os
import sys
import threading


def _no_threads():
    """Starting a thread fails in Pyodide. The converter's heartbeat thread is optional; make that failure quiet."""
    real = threading.Thread.start

    def start(self, *a, **k):
        try:
            return real(self, *a, **k)
        except RuntimeError:
            return None
    threading.Thread.start = start


def prepare(cores=1):
    os.environ.setdefault("TOSTEP_PROFILE", "potato")        # the memory-light loader: a browser tab has little memory
    os.environ["TOSTEP_WEB"] = "1"
    for name in ("psutil", "pyfqmr", "segno", "mapbox_earcut"):      # rtree comes from the shim (shims/rtree) instead
        if name not in sys.modules:
            sys.modules[name] = None                          # "import" raises ImportError, the code's own fallback runs
    _no_threads()


def presets():
    from tostep.plugins.mesh2step import presets as P
    return [{"id": p["id"], "name": p["name"], "tag": p["tag"], "line": p["line"]} for p in P.PRESETS] + [P.DEFAULT]


def convert(src, out, preset="quick", units="mm", log=print, progress=lambda f: None):
    """Mesh file -> STEP file. Returns the summary text."""
    from tostep.core.job import Job, scale_for
    from tostep.plugins import mesh2step as M
    from tostep.plugins.mesh2step import presets as P
    raw = dict(P.settings(preset))
    raw["units"] = units
    p = M.coerce(raw)
    job = Job(plugin="mesh2step", kind="convert", src=src, out=out, params=p, scale=scale_for(units),
              log=lambda s: [log(x) for x in (str(s).splitlines() or [""])], progress=progress)
    rep = M.run(job)
    return rep.summary() if rep is not None else ""
