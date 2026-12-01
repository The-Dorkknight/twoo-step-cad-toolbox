# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
addons — install or update a plug-in that is kept outside the toolbox (Unslice, for example) from its zip
or its folder. (0.11.6)

What it does:
  * finds the plug-in inside what it is given: the folder holding a manifest.toml (a whole repository zip
    is fine: unslice-0.2.0.zip/unslice/plugins/unslice/manifest.toml is found);
  * refuses one that is built into the toolbox (that is updated with the toolbox), one whose manifest is
    broken, and a zip with paths that climb out of it or unpack to more than 500 MB;
  * compares its version with the copy already installed in the toolbox's plugins/ folder (and with a copy
    someone dropped into tostep/plugins/ by hand): newer or the same is installed over it; older is refused
    unless forced (a downgrade);
  * swaps the folder in whole (the old one is moved aside first and put back if anything fails), so a half
    copied plug-in is never left behind.

The toolbox reads its plug-ins when it starts: after installing, close the toolbox window and start it again.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass, field

from . import manifest as mf
from . import registry

MAX_UNPACKED = 500 * 1024 * 1024
MAX_DEPTH = 5                                 # how deep inside the zip/folder the manifest may be


@dataclass
class Result:
    ok: bool = False
    lines: list = field(default_factory=list)
    id: str = ""
    version: str = ""
    restart: bool = False


def version_key(v):
    """'0.2.0-wip' -> ((0, 2, 0), 0); a release sorts after its -wip/-beta of the same number."""
    m = re.match(r"^\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(.*)$", v or "")
    if not m:
        return ((0, 0, 0), 0)
    nums = tuple(int(x or 0) for x in m.group(1, 2, 3))
    return (nums, 1 if not m.group(4).strip(" -+.") else 0)


def _find_manifests(root):
    out = []
    base = root.rstrip(os.sep).count(os.sep)
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("__pycache__", "tests", "examples"))
        if d.count(os.sep) - base > MAX_DEPTH:
            dirs[:] = []
            continue
        if "manifest.toml" in files:
            out.append(d)
            dirs[:] = []                         # a plug-in's own subfolders are not plug-ins
    return out


def _safe_extract(zpath, dest):
    with zipfile.ZipFile(zpath) as z:
        total = 0
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in name.split("/"):
                raise ValueError(f"the zip has a path that climbs out of it ({info.filename}); not unpacked")
            total += info.file_size
            if total > MAX_UNPACKED:
                raise ValueError("the zip unpacks to more than 500 MB; not unpacked")
        z.extractall(dest)


def _installed_copies(pid):
    """Folders where this add-on is now: the toolbox's plugins/ folder, and a hand-dropped copy in tostep/plugins/."""
    out = []
    for root, builtin_folder in ((registry.addon_dir(), False), (registry.BUILTIN, True)):
        d = os.path.join(root, pid)
        mp = os.path.join(d, "manifest.toml")
        if os.path.isfile(mp):
            try:
                m = mf.load(mp)
                ver = m.version
                dropped = builtin_folder and not str(m.entry or m.cli_hooks or "").startswith("tostep.plugins.")
            except Exception:                     # noqa: a broken copy is replaced all the same
                ver, dropped = "?", builtin_folder
            if builtin_folder and not dropped:
                continue                          # a real built-in: handled by the caller
            out.append((d, ver))
    return out


def inspect(src):
    """(folder of the plug-in, Manifest, temp dir to delete or None) for a zip or a folder; ValueError if none."""
    tmp = None
    if os.path.isfile(src) and zipfile.is_zipfile(src):
        tmp = tempfile.mkdtemp(prefix="tostep-addon-")
        _safe_extract(src, tmp)
        root = tmp
    elif os.path.isdir(src):
        root = src
    else:
        raise ValueError(f"{src} is not a .zip or a folder")
    found = _find_manifests(root)
    if not found:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        raise ValueError("no plug-in in it (no manifest.toml found)")
    if len(found) > 1:
        # a repository may hold one plug-in only; several are installed one by one
        names = ", ".join(os.path.basename(f) for f in found)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        raise ValueError(f"it holds {len(found)} plug-ins ({names}); install them one at a time")
    folder = found[0]
    try:
        m = mf.load(os.path.join(folder, "manifest.toml"))
    except mf.ManifestError as e:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        raise ValueError(f"its manifest is not right: {e}")
    return folder, m, tmp


def install(src, force=False, log=None):
    """Install or update the plug-in in `src` (a .zip or a folder) into the toolbox's plugins/ folder."""
    r = Result()

    def say(s):
        r.lines.append(s)
        if log:
            log(s)

    try:
        folder, m, tmp = inspect(src)
    except (ValueError, zipfile.BadZipFile, OSError) as e:
        say(f"Not installed: {e}")
        return r
    r.id, r.version = m.id, m.version
    try:
        say(f"Found the plug-in {m.name} ({m.id}) {m.version} [{m.status}]")
        if os.path.isfile(os.path.join(registry.BUILTIN, m.id, "manifest.toml")) and not any(
                d.startswith(registry.BUILTIN) for d, _ in _installed_copies(m.id)):
            say(f"Not installed: '{m.id}' is built into the toolbox; it is updated with the toolbox itself.")
            return r
        if str(m.entry).startswith("tostep.plugins."):
            say("Not installed: its code says it is a built-in plug-in (entry tostep.plugins...).")
            return r
        copies = _installed_copies(m.id)
        new = version_key(m.version)
        for d, ver in copies:
            old = version_key(ver) if ver != "?" else ((0, 0, 0), 0)
            where = "the toolbox's plugins folder" if d.startswith(registry.addon_dir()) else d
            if old > new and not force:
                say(f"Not installed: {ver} is already installed in {where}, which is newer than {m.version}. "
                    f"Install it anyway with force (a downgrade).")
                return r
            say(f"Replacing {ver} in {where}" if ver != m.version else f"Reinstalling {ver} in {where}")
        if not copies:
            say("Not installed before: adding it")
        dest_root = registry.addon_dir()
        os.makedirs(dest_root, exist_ok=True)
        dest = os.path.join(dest_root, m.id)
        stage = os.path.join(dest_root, f".{m.id}.new")
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(folder, stage, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        moved = []
        try:
            for d, _ in copies:                     # move every old copy aside (a hand-dropped one too)
                aside = os.path.join(os.path.dirname(d), f".{os.path.basename(d)}.old-{stamp}")
                os.replace(d, aside)
                moved.append((d, aside))
            os.replace(stage, dest)
        except OSError as e:
            for d, aside in reversed(moved):         # put things back as they were
                if not os.path.exists(d):
                    os.replace(aside, d)
            shutil.rmtree(stage, ignore_errors=True)
            say(f"Not installed: could not swap the folders ({e}); the old copy is left as it was.")
            return r
        for _, aside in moved:
            shutil.rmtree(aside, ignore_errors=True)
        r.ok = True
        r.restart = True
        say(f"Installed {m.name} {m.version} in {dest}")
        reg = registry.discover(fresh=True)
        p = reg.plugins.get(m.id)
        if p is not None and p.problem:
            say(f"Note: it is installed but cannot be used yet: {p.problem}")
        tab = f"its tab, \u201c{m.web_title}\u201d," if m.web_tab else "it"
        say(f"Restart the toolbox to see {tab} (the Restart button here, or close the toolbox's terminal window "
            f"and start it again: closing only the browser tab does not stop it).")
        return r
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def installed():
    """Every plug-in the toolbox can see: id, name, version, status, where from, and why it cannot be used."""
    reg = registry.discover(fresh=True)
    out = [{"id": p.id, "name": p.m.name, "version": p.m.version, "status": p.m.status, "builtin": p.builtin,
            "source": p.source, "problem": p.problem, "tab": p.m.web_title if p.m.web_tab else "", "tabid": p.m.web_tab} for p in sorted(reg.plugins.values(), key=lambda p: p.id)]
    errs = [{"folder": n, "error": e} for n, e in reg.errors]
    return out, errs
