# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
web_entry — what the browser pages call inside Pyodide: describe(), run() and preview().

Pyodide has no processes, no real threads and no psutil, so this file says so up front (the converter already
copes with a missing psutil, pyfqmr, segno and mapbox-earcut; rtree is replaced by a small stand-in in shims/)
and runs a plug-in in this one thread, exactly as the desktop worker does (tostep/core/worker.py).
pyfqmr and mapbox-earcut are used when the page could load a browser build of them (see docs/app/tools.json).
The same file is run by tests/test_web_app.py on a normal Python with those modules blocked.
"""
import json
import os
import sys
import threading
import time

WEB_TOOLS = ("mesh2step", "jetwash", "cad2step", "image2step", "scad2step")     # hardpoint stays desktop-only


def _no_threads():
    """Starting a thread fails in Pyodide. Threads in the converter are optional (heartbeat); make that failure quiet."""
    real = threading.Thread.start

    def start(self, *a, **k):
        try:
            return real(self, *a, **k)
        except RuntimeError:
            return None
    threading.Thread.start = start


def prepare(optional_loaded=()):
    os.environ.setdefault("TOSTEP_PROFILE", "potato")        # the memory-light loader: a browser tab has little memory
    os.environ["TOSTEP_WEB"] = "1"
    for name in ("psutil", "pyfqmr", "segno", "mapbox_earcut"):
        if name in optional_loaded:
            continue
        try:
            __import__(name)
        except Exception:                                    # not there: make "import" fail fast, the code's own fallback runs
            sys.modules[name] = None
    _no_threads()


def _plugin(pid):
    from tostep.core import registry
    if pid not in WEB_TOOLS:
        raise ValueError("%s is not offered in the browser" % pid)
    p = registry.discover().plugins.get(pid)
    if p is None or p.problem:
        raise ValueError("plug-in %s is not available%s" % (pid, (": " + p.problem) if p and p.problem else ""))
    return p


def describe(pid):
    """What a tool page needs: name, inputs, output pattern, its settings (from the manifest), presets for mesh2step."""
    m = _plugin(pid).m
    out = {"id": m.id, "name": m.web_title or m.name, "summary": m.summary, "inputs": list(m.inputs), "output": m.output,
           "preview": bool(m.preview), "mesh_preview": bool(m.mesh_preview),
           "params": [{"name": q.name, "type": q.type, "default": q.default, "help": q.help, "choices": list(q.choices or ()),
                       "min": q.min, "max": q.max, "advanced": bool(q.advanced), "group": q.group}
                      for q in m.params if q.type in ("bool", "int", "float", "choice", "str")]}
    if pid == "mesh2step":
        from tostep.plugins.mesh2step import presets as P
        out["presets"] = [dict(id=p["id"], name=p["name"], tag=p["tag"], line=p["line"], pic=p["pic"], pq=p["pq"], settings=P.settings(p["id"])) for p in P.PRESETS]
    return json.dumps(out)


def run(pid, src, out, params_json="{}", log=print, progress=lambda f: None):
    """One job, as the desktop worker runs it. Returns JSON: summary, seconds, ok."""
    from tostep.core import params as _params
    from tostep.core.job import Job, scale_for
    plugin = _plugin(pid)
    m = plugin.m
    raw = json.loads(params_json or "{}")
    p = dict(raw) if m.raw_params else _params.coerce(m, raw)
    t0 = time.time()
    job = Job(plugin=m.id, kind=m.kind, src=src, out=out, params=p, scale=scale_for(p.get("units", "mm")),
              log=lambda s: [log(x) for x in (str(s).splitlines() or [""])], progress=progress)
    rep = plugin.run_function()(job)
    ok = rep is not None and getattr(rep, "ok", True) is not False
    return json.dumps({"summary": rep.summary() if rep is not None else "", "seconds": round(time.time() - t0, 2), "ok": ok})


def preview(path, kind="result", scale=1.0):
    """Triangles + colours for the page's 3D preview (the same data the desktop preview draws)."""
    from tostep.core import preview3d
    ext = os.path.splitext(path)[1].lower()
    if kind == "mesh" and ext not in (".step", ".stp"):
        return json.dumps(preview3d.mesh_preview(path, scale))
    return json.dumps(preview3d.step_preview(path))


# kept for the first browser build's page and tests
def convert(src, out, preset="quick", units="mm", log=print, progress=lambda f: None):
    from tostep.plugins.mesh2step import presets as P
    raw = dict(P.settings(preset))
    raw["units"] = units
    return json.loads(run("mesh2step", src, out, json.dumps(raw), log, progress))["summary"]
