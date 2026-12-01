# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
tidy — leftover files from an older version, after a new one was copied over it (0.11.4).

Copying a new release over the old folder replaces every file the new one has, but keeps every file the old one had
and the new one does not. Most of those do nothing, but a leftover plug-in folder or module under tostep/ is still
found and loaded. Every release carries RELEASE_FILES.txt, the list of its files; anything else in the app's own
folders is a leftover.

    python tools/tidy_install.py            lists the leftovers and asks before moving them
    python tools/tidy_install.py --yes      moves them without asking
    python -m tostep.core.tidy --write-list (for the maintainer: writes RELEASE_FILES.txt before a release is zipped)

Leftovers are MOVED into _old_files/<date and time>/, never deleted, so nothing is lost. Your own things are never
touched: Files/, Output/, runtime/, plugins/ (installed add-ons), settings.json, tostep_location.txt, logs, .git and virtual environments.
At start-up the app moves leftovers under tostep/ (the code: the only place where they can change what the app does)
by itself, unless the folder is a git repository (a developer's copy, where new files are expected).
"""
from __future__ import annotations

import os
import shutil
import sys
import time

LIST = "RELEASE_FILES.txt"
OLD = "_old_files"
KEEP_TOP = {"runtime", "Output", "Files", ".git", ".venv", "venv", OLD, "dist", "build", ".pytest_cache", ".idea",
            ".vscode"}
KEEP_FILES = {"settings.json", "tostep_location.txt", ".DS_Store", "Thumbs.db", "desktop.ini"}
KEEP_SUFFIX = (".log", ".pyc", ".pyo")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADDONS = "plugins"          # (0.11.6) installed add-on plug-ins (Unslice...): never listed, never moved


def _files(root):
    """Every file of the app's own, as relative paths with forward slashes (your own things and caches left out)."""
    out = []
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        if rel == ".":
            dirs[:] = [x for x in dirs if x not in KEEP_TOP]
            rel = ""
        dirs[:] = [x for x in dirs if x != "__pycache__" and not x.endswith(".egg-info")]
        if rel == ADDONS:                     # (0.11.6) the add-on folder is the user's: only its README is ours
            dirs[:] = []
            files = [f for f in files if f == "README.md"]
        for f in files:
            if f in KEEP_FILES or f.endswith(KEEP_SUFFIX):
                continue
            out.append((rel + "/" + f) if rel else f)
    return sorted(out)


def write_list(root=ROOT):
    names = sorted(set(_files(root)) | {LIST})
    with open(os.path.join(root, LIST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# The files of this release (tostep/core/tidy.py): anything else in the app's folders is left over\n")
        fh.write("\n".join(names) + "\n")
    return len(names)


def leftovers(root=ROOT, only=None):
    """Files in the app's folders that this release does not have; [] when there is no list (nothing to go by)."""
    path = os.path.join(root, LIST)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        known = {ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")}
    extra = [f for f in _files(root) if f not in known]
    if only:
        extra = [f for f in extra if any(f == p or f.startswith(p.rstrip("/") + "/") for p in only)]
    return extra


def move(root, names, log=print):
    """Move the named files into _old_files/<date and time>/ (same sub-folders). Returns that folder or None."""
    if not names:
        return None
    dest = os.path.join(root, OLD, time.strftime("%Y-%m-%d_%H%M%S"))
    for f in names:
        src = os.path.join(root, *f.split("/"))
        to = os.path.join(dest, *f.split("/"))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.move(src, to)
    # folders the move left empty go too (only empty ones, under the app's own folders)
    for f in names:
        d = os.path.dirname(os.path.join(root, *f.split("/")))
        while os.path.abspath(d) != os.path.abspath(root):
            try:
                if os.listdir(d) and not all(x == "__pycache__" for x in os.listdir(d)):
                    break
                shutil.rmtree(d) if os.listdir(d) else os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)
    log(f"Moved {len(names)} file(s) left over from an older version into {dest} (nothing was deleted)")
    return dest


def _rescue_addons(root, extra, log=print):
    """(0.11.6) An add-on copied by hand into tostep/plugins/<id>/ (its entry is not tostep.plugins...) is moved into
    the add-on folder plugins/<id>/ (where it belongs and is kept) instead of into _old_files. Returns what is left."""
    pre = "tostep/plugins/"
    ids = sorted({f[len(pre):].split("/")[0] for f in extra if f.startswith(pre) and f.count("/") >= 3})
    for pid in ids:
        src = os.path.join(root, "tostep", "plugins", pid)
        mp = os.path.join(src, "manifest.toml")
        dest = os.path.join(root, ADDONS, pid)
        if not os.path.isfile(mp) or os.path.exists(dest):
            continue
        try:
            with open(mp, encoding="utf-8") as fh:
                text = fh.read()
            if "tostep.plugins." in text or 'entry' not in text:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.move(src, dest)
            log(f"The add-on '{pid}' was in the toolbox's own code folder; moved it to {dest}, where add-ons go")
            extra = [f for f in extra if not f.startswith(pre + pid + "/")]
        except OSError:
            continue
    return extra


def at_startup(root=ROOT, log=print):
    """The app's own check: leftovers in the code (tostep/) are moved aside, so an old plug-in or module cannot be
    loaded by the new version. Not in a git repository (a developer's copy). Never raises."""
    try:
        if os.path.isdir(os.path.join(root, ".git")):
            return None
        extra = leftovers(root, only=("tostep",))
        extra = _rescue_addons(root, extra, log)
        return move(root, extra, log)
    except Exception as e:  # noqa
        log(f"(The check for files left over from an older version did not run: {e})")
        return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--write-list" in argv:
        print(f"{LIST}: {write_list()} files")
        return 0
    extra = leftovers()
    if not os.path.exists(os.path.join(ROOT, LIST)):
        print(f"No {LIST} here (a developer's copy?): nothing to compare against.")
        return 0
    if not extra:
        print("No leftover files: this folder holds exactly this release (and your own files).")
        return 0
    print(f"{len(extra)} file(s) here are not part of this release (left over from an older version):")
    for f in extra[:200]:
        print("   " + f)
    if len(extra) > 200:
        print(f"   … and {len(extra) - 200} more")
    if "--yes" not in argv:
        try:
            ans = input(f"Move them into {OLD}/ (nothing is deleted)? [y/N] ").strip().lower()
        except EOFError:
            ans = ""
        if ans not in ("y", "yes"):
            print("Left as they are.")
            return 0
    move(ROOT, extra)
    return 0


if __name__ == "__main__":
    sys.exit(main())
