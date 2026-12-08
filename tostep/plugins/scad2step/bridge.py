# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
scad_bridge — the server side of the "SCAD → STEP" tab.

The conversion itself is scad2step_core.py (the SCAD2STEP engine: OpenSCAD evaluates the model
to a CSG tree, which is rebuilt as real B-rep geometry). This file only holds what the web
interface needs around it: picking a file from disk (so `include`/`use` libraries beside it are
found), finding OpenSCAD, the model's Customizer parameters, and the live link.

scad2step_core imports the CAD library, so it is imported only when something here needs it.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time

SCAD_EXT = {".scad", ".csg"}


def core():
    from tostep.plugins.scad2step import scad2step_core
    return scad2step_core


# ------------------------------------------------------------------ files
def native_open_dialog(start=""):
    """Ask the OS for a file path with its own file dialog. None if cancelled or unavailable."""
    start = start or os.path.expanduser("~")
    try:
        if sys.platform == "darwin":
            scr = ('POSIX path of (choose file with prompt "Choose an OpenSCAD model" '
                   'of type {"scad", "csg", "public.item"})')
            r = subprocess.run(["osascript", "-e", scr], capture_output=True, text=True, timeout=600)
            return r.stdout.strip() or None
        if sys.platform.startswith("win"):
            ps = ("Add-Type -AssemblyName System.Windows.Forms;"
                  "$d=New-Object System.Windows.Forms.OpenFileDialog;"
                  "$d.Filter='OpenSCAD (*.scad;*.csg)|*.scad;*.csg|All files (*.*)|*.*';"
                  "$d.Title='Choose an OpenSCAD model';"
                  "$f=New-Object System.Windows.Forms.Form;$f.TopMost=$true;"
                  "if($d.ShowDialog($f) -eq 'OK'){Write-Output $d.FileName}")
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True,
                               text=True, timeout=600, creationflags=0x08000000)
            return r.stdout.strip() or None
        if shutil.which("zenity"):
            r = subprocess.run(["zenity", "--file-selection", "--title=Choose an OpenSCAD model",
                                "--file-filter=OpenSCAD | *.scad *.csg", "--file-filter=All files | *",
                                f"--filename={start.rstrip('/')}/"], capture_output=True, text=True, timeout=600)
            return r.stdout.strip() or None
        if shutil.which("kdialog"):
            r = subprocess.run(["kdialog", "--getopenfilename", start, "*.scad *.csg|OpenSCAD models"],
                               capture_output=True, text=True, timeout=600)
            return r.stdout.strip() or None
    except Exception:
        return None
    return None


def add_local(app, path):
    """Register a .scad/.csg on this computer (not copied, so its libraries are found)."""
    path = os.path.abspath(os.path.expanduser(path.strip().strip('"')))
    if not os.path.isfile(path):
        raise ValueError("File not found: " + path)
    if os.path.splitext(path)[1].lower() not in SCAD_EXT:
        raise ValueError("Choose a .scad (or .csg) file")
    fid = secrets.token_hex(6)
    app.files[fid] = {"path": path, "name": os.path.basename(path), "local": True}
    c = core()
    rec = [path] + [p for p in c.load_settings().get("recent", []) if p != path]
    c.save_settings(recent=rec[:8])
    return fid


def add_upload(app, name, reader, size, group=""):
    """A dropped-in file: saved into its own work folder (shared with the files dropped at the same time, so they find
    each other), so it has no live link."""
    fid = secrets.token_hex(6)
    group = "".join(ch for ch in (group or "") if ch.isalnum())[:24]
    d = os.path.join(app.work, "g" + group if group else fid)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name)
    left = size
    with open(path, "wb") as f:
        while left > 0:
            chunk = reader(min(1 << 20, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    app.files[fid] = {"path": path, "name": name, "local": False}
    return fid


def pick_main(app, fids):
    """Of several dropped files, the model itself: the one nothing else uses, that uses the most others."""
    import re
    names = {fid: app.files[fid]["name"] for fid in fids if fid in app.files}
    text = {}
    for fid in names:
        try:
            text[fid] = open(app.files[fid]["path"], encoding="utf-8", errors="replace").read()
        except OSError:
            text[fid] = ""
    used = lambda fid: any(re.search(r"(use|include)\s*<[^>]*" + re.escape(names[fid]) + r"\s*>", text[o]) for o in names if o != fid)
    uses = lambda fid: sum(1 for o in names if o != fid and re.search(r"(use|include)\s*<[^>]*" + re.escape(names[o]) + r"\s*>", text[fid]))
    scads = [f for f in names if names[f].lower().endswith(".scad")] or list(names)
    top = [f for f in scads if not used(f)] or scads
    return max(top, key=lambda f: (uses(f), -list(names).index(f)))


def file_info(app, fid):
    f = app.files.get(fid)
    if not f or os.path.splitext(f["name"])[1].lower() not in SCAD_EXT:
        raise KeyError("Choose a file first")
    is_scad = f["path"].lower().endswith(".scad")
    return {"id": fid, "name": f["name"], "path": f["path"] if f.get("local") else "",
            "local": bool(f.get("local")), "params": core().scan_parameters(f["path"]) if is_scad else []}


def defines_from(values, params):
    """OpenSCAD -D values for the Customizer fields the user changed (unchanged ones are left out)."""
    out = {}
    known = {q["name"]: q for q in params}
    for k, v in (values or {}).items():
        q = known.get(k)
        if q is None:
            continue
        v = str(v).strip()
        if q["kind"] == "string":
            v = json.dumps(v)
        elif q["kind"] == "bool":
            v = "true" if v in ("true", "True", "1", "on") else "false"
        elif q["kind"] == "number":
            try:
                float(v)
            except ValueError:
                continue
        if v != q["value"]:
            out[k] = v
    return out


def job_params(app, fid, opts, values):
    """The worker's parameter dictionary for one SCAD → STEP job."""
    f = app.files[fid]
    is_scad = f["path"].lower().endswith(".scad")
    params = core().scan_parameters(f["path"]) if is_scad else []
    return {"units": opts.get("units", "mm"), "faceted_fn": int(float(opts.get("faceted_fn") or 8)),
            "verify": bool(opts.get("verify", True)), "smooth_outlines": bool(opts.get("smooth_outlines", True)),
            "find_related": bool(opts.get("find_related", True)),
            "formats": "".join(["both"] if len(_formats(opts.get("formats"))) > 1 else _formats(opts.get("formats"))), "stl_quality": opts.get("stl_quality") or "normal",
            "exclude": [int(i) for i in (opts.get("exclude") or []) if str(i).isdigit()],
            "cache_dir": os.path.join(app.work, "scad_cache"),
            "defines": defines_from(values, params), "openscad": core().load_settings().get("openscad", "")}


def _formats(v):
    """'step' | 'stl' | 'both' (or a list) -> a list of formats."""
    if isinstance(v, (list, tuple)):
        out = [str(x).lower() for x in v if str(x).lower() in ("step", "stl")]
    else:
        out = {"stl": ["stl"], "both": ["step", "stl"]}.get(str(v or "step").lower(), ["step"])
    return out or ["step"]


def scad_params(p, scale):
    """core.ScadParams from the worker's dictionary."""
    return core().ScadParams(defines=dict(p.get("defines") or {}), scale=scale,
                             faceted_fn=int(p.get("faceted_fn") or 8), verify=bool(p.get("verify", True)),
                             smooth_outlines=bool(p.get("smooth_outlines", True)),
                             find_related=bool(p.get("find_related", True)),
                             formats=tuple(_formats(p.get("formats"))), stl_quality=p.get("stl_quality") or "normal",
                             exclude=tuple(p.get("exclude") or ()), cache_dir=p.get("cache_dir") or "",
                             openscad=p.get("openscad") or "")


# ------------------------------------------------------------------ OpenSCAD
def openscad_status(app, refresh=False):
    if getattr(app, "oscad_info", None) is None or refresh:
        c = core()
        cmd = c.find_openscad()
        info = {"found": bool(cmd), "cmd": " ".join(cmd) if cmd else "", "version": ""}
        if cmd:
            try:
                r = subprocess.run(cmd + ["--version"], capture_output=True, text=True, timeout=60,
                                   **c._nowindow())
                info["version"] = (r.stdout + r.stderr).strip().splitlines()[-1]
            except Exception:
                pass
        app.oscad_info = info
    return app.oscad_info


def search_in_app_folder(app):
    """The 'I have it' button: look through the Twoo STEP folder and everything below it."""
    c = core()
    r = c.search_folder()
    if r["found"]:
        openscad_status(app, refresh=True)
    r["status"] = openscad_status(app)
    return r


def app_folder_info():
    c = core()
    return {"folder": c.app_folder(), "platform": sys.platform,
            "what": {"darwin": "OpenSCAD.app (drag it out of the OpenSCAD .dmg)",
                     "win32": "the unzipped OpenSCAD folder (with openscad.exe in it)"}.get(
                         sys.platform, "the OpenSCAD AppImage")}


def open_app_folder():
    folder = core().app_folder()
    if sys.platform == "darwin":
        subprocess.Popen(["open", folder])
    elif sys.platform.startswith("win"):
        os.startfile(folder)                       # noqa: Windows only
    else:
        subprocess.Popen(["xdg-open", folder])
    return folder


def set_openscad(app, path):
    path = (path or "").strip().strip('"')
    c = core()
    if path and os.path.isdir(path) and not path.endswith(".app"):       # a folder: look inside it (and below)
        r = c.search_folder(path)
        if r["found"]:
            return openscad_status(app, refresh=True)
        raise ValueError("No working OpenSCAD found in that folder. " + " ".join(r["hints"]))
    if path and not c.find_openscad(path):
        raise ValueError("OpenSCAD didn't start from that location. " + (c.why_not([path]) if os.path.exists(path) else
                         "That location doesn't exist.") + (" " + c.MAC_BLOCKED if sys.platform == "darwin" else ""))
    c.save_settings(openscad=path)
    return openscad_status(app, refresh=True)


# ---- install OpenSCAD (runs in the background; the page polls for its lines)
def install_start(app, method):
    import threading
    st = getattr(app, "oscad_install", None)
    if st and st.get("running"):
        raise ValueError("An install is already running")
    c = core()
    if method == "link":
        import webbrowser
        webbrowser.open(c.DOWNLOADS)
        return {"running": False, "done": True, "ok": True, "message": "The download page was opened in your browser.", "lines": []}
    st = app.oscad_install = {"running": True, "done": False, "ok": False, "message": "", "lines": [], "frac": 0.0}

    def work():
        try:
            st["message"] = c.install_openscad(method, lambda s: st["lines"].append(s), lambda f: st.update(frac=f))
            st["ok"] = True
        except Exception as e:      # noqa: the sentence is for the user
            st["message"] = str(e)
        finally:
            st["running"], st["done"] = False, True
            if st["ok"]:
                try:
                    openscad_status(app, refresh=True)
                except Exception:
                    pass
    threading.Thread(target=work, daemon=True).start()
    return {"running": True}


def install_state(app, since=0):
    st = getattr(app, "oscad_install", None) or {"running": False, "done": False, "lines": []}
    return {**{k: v for k, v in st.items() if k != "lines"}, "lines": st["lines"][since:], "next": len(st["lines"]),
            "openscad": openscad_status(app)}


def related_info(app, fid):
    """What else this model needs (page's 'Other files' box)."""
    f = app.files.get(fid)
    if not f:
        raise KeyError("Choose a file first")
    r = core().scan_related(f["path"])
    short = lambda p: os.path.basename(p)
    return {"uses": [short(p) for p in r["uses"]],
            "missing": [{"name": m["name"], "found": m["found"][:1]} for m in r["missing"]],
            "related": [{"name": short(x["path"]), "path": x["path"], "provides": x["provides"][:5]} for x in r["related"]],
            "local": bool(f.get("local")), "folder": os.path.dirname(f["path"])}


# ---- the "choose bodies" list (builds the model in the background; the page polls for it)
def bodies_start(app, fid, opts, values):
    f = app.files.get(fid)
    if not f:
        raise KeyError("Choose a file first")
    st = getattr(app, "scad_bodies", None)
    if st and st.get("running"):
        raise ValueError("The bodies are already being listed")
    c = core()
    jp = job_params(app, fid, opts, values)
    jp["exclude"] = []
    prm = scad_params(jp, app_units(opts))
    prm.verify = False
    st = app.scad_bodies = {"running": True, "done": False, "error": "", "lines": [], "frac": 0.0, "bodies": [], "file": fid}

    def work():
        try:
            with app.run_lock:
                st["bodies"] = c.scan_bodies(f["path"], prm, log=lambda m: st["lines"].extend(str(m).splitlines() or [""]),
                                             progress=lambda x: st.update(frac=x))
        except c.ScadError as e:
            st["error"] = str(e)
        except Exception as e:      # noqa: the sentence is for the user
            st["error"] = str(e) or e.__class__.__name__
        finally:
            st["running"], st["done"] = False, True
    threading.Thread(target=work, daemon=True).start()
    return {"running": True}


def bodies_state(app, since=0):
    st = getattr(app, "scad_bodies", None)
    if not st:
        return {"running": False, "done": False, "lines": [], "next": 0}
    out = {k: v for k, v in st.items() if k not in ("lines", "bodies")}
    out.update(lines=st["lines"][since:], next=len(st["lines"]))
    if st["done"] and not st["error"]:
        out["bodies"] = st["bodies"]
    return out


def recent(app):
    try:
        return [p for p in core().load_settings().get("recent", []) if os.path.exists(p)]
    except Exception:
        return []


def open_in_openscad(path):
    c = core()
    cmd = c.find_openscad()
    if cmd and path and os.path.exists(path):
        if sys.platform == "darwin" and ".app/Contents/MacOS/" in cmd[0]:
            app = cmd[0].split("/Contents/MacOS/")[0]            # the Mac way: open the app with the file
            subprocess.Popen(["open", "-a", app, path])
        else:
            subprocess.Popen(cmd + [path], **c._nowindow())


# ------------------------------------------------------------------ live link
def start_watch(app, fid, opts, values, out_dir):
    """Re-export next to the .scad (or into Output) every time it, or a library it uses, is saved."""
    stop_watch(app)
    f = app.files.get(fid)
    if not f or not f.get("local"):
        raise ValueError("The live link needs a file chosen from this computer (not dropped in)")
    c = core()
    jp = job_params(app, fid, opts, values)
    prm = scad_params(jp, app_units(opts))
    prm.verify = False                       # keep each update quick
    stem = os.path.splitext(f["name"])[0]
    out = (os.path.join(os.path.dirname(f["path"]), stem + ".step") if opts.get("where", "beside") == "beside"
           else os.path.join(out_dir, stem + ".step"))
    w = {"file": f["path"], "out": out, "stop": threading.Event(), "log": [], "runs": 0,
         "ok": None, "when": "", "summary": ""}

    def log(s):
        w["log"].extend(str(s).splitlines() or [""])
        del w["log"][:-400]

    def done(rep, err):
        w["runs"] += 1
        w["when"] = time.strftime("%H:%M:%S")
        w["ok"] = rep is not None and rep.is_solid
        w["summary"] = rep.summary() if rep else f"ERROR: {err}"

    def loop():
        c.watch(f["path"], out, prm, log=log, stop=w["stop"].is_set, on_done=done, lock=app.run_lock)
    w["thread"] = threading.Thread(target=loop, daemon=True)
    app.watcher = w
    w["thread"].start()
    return out


def stop_watch(app):
    w = getattr(app, "watcher", None)
    if w:
        w["stop"].set()
        app.watcher = None


def watch_state(app, since):
    w = getattr(app, "watcher", None)
    if not w:
        return {"on": False}
    return {"on": True, "file": w["file"], "out": w["out"], "runs": w["runs"], "ok": w["ok"],
            "when": w["when"], "summary": w["summary"],
            "log": w["log"][since:] if since <= len(w["log"]) else w["log"], "next": len(w["log"])}


def app_units(opts):
    return {"mm": 1.0, "inches": 25.4, "in": 25.4, "cm": 10.0, "m": 1000.0}.get(opts.get("units", "mm"), 1.0)
