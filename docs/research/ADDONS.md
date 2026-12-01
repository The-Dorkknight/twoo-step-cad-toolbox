<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Add-on plug-ins and the missing lxml (0.11.6-wip, 30 November 2026)

## The report

A screenshot of the diagnostic window: *overhang test.3mf*, Mesh → STEP, error `No module named 'lxml'`.
And: "I've put Unslice in the plug-in folder, and also tried launching Unslice then pointing it at the Twoo STEP
folder. Neither adds Unslice as a button." Later: "I copied Unslice into plugins and it was gone."

## What was really going on

| Symptom | Cause | Fix |
|---|---|---|
| Every .3mf fails | trimesh reads 3MF through lxml; lxml was never in `requirements.txt`, so the portable runtime did not have it (it was on the developer machine, so tests passed) | `tostep/core/threemf.py`: a standard-library reader that takes over when lxml is missing; `lxml` added to requirements (the launcher reinstalls when that file changes) |
| Copy in `tostep/plugins/` gives no tab | (1) the registry imported built-in folders as `tostep.plugins.<id>`, but an add-on's entry is `unslice:run` → `No module named 'unslice'`; (2) **the start-up tidy-up (0.11.4) moves unknown files under `tostep/` into `_old_files/`**, as leftovers from an older version, so on the next start the copy was gone | registry: a folder whose entry is not `tostep.plugins.…` is loaded as an add-on; tidy: such a folder is moved to `plugins/` instead of `_old_files/` |
| No place to put an add-on | the only routes were the built-in folder (wrong, see above) and `TOSTEP_PLUGIN_PATH` (an environment variable, set by Unslice's launcher) | a `plugins/` folder in the toolbox, scanned at start-up, never listed in `RELEASE_FILES.txt` and never tidied |
| No way to update | — | `tostep/core/addons.py`, Install tab card, `plugins install` command |

## How install/update decides

1. Unpack the zip to a temporary folder. Refuse it if a name is absolute, has a drive letter or `..` (zip-slip), or
   if the total unpacked size passes 500 MB.
2. Find the folder holding `manifest.toml`, up to 5 levels deep, skipping `tests/`, `examples/` and hidden folders
   (the Unslice repository zip has the plug-in at `unslice/plugins/unslice/`). More than one plug-in: refused.
3. Parse the manifest with the same code as the registry. Refuse a built-in id, or an entry under `tostep.plugins.`.
4. Compare versions: `x.y.z` numerically, a release above its own `-wip`. Newer or the same: replace. Older:
   refused unless *allow going back* / `--force`.
5. Copy into `plugins/.<id>.new`, move every old copy aside (`plugins/<id>`, and a hand-dropped
   `tostep/plugins/<id>`), rename the new one in, delete the old ones. If a rename fails, the old copies are put back.
6. Rescan the registry and report whether the plug-in can be used (a missing requirement shows here), then: restart
   the toolbox (the page and its routes are built once at start-up).

## Measured

On the 2-core cloud Linux machine, with the real `unslice_v0.2.0-wip.zip`:

- install from the command line and through `/api/plugin_install`: both report *Installed Unslice 0.2.0-wip*;
  the second run says *Reinstalling 0.2.0-wip*;
- `run_tostep.py plugins` lists `unslice 0.2.0-wip [experimental, installed in the toolbox's plugins folder]`;
- the page built afterwards has the *G-code → STEP* tab;
- `run_tostep.py unslice examples/block-with-hole_cura.gcode` → STEP + STL (268 triangles) + adhesion body, 22 s
  wall time (its STEP step runs in a subprocess, which also found the add-on);
- 3MF reader: a Bambu-style project with two components in `3D/Objects/object_1.model` (one turned 90°, both
  offset, the build item moved +100, +100, +2) gives 24 faces, 800 mm³ and bounds (95, 95, 0)–(110, 105, 8),
  which is what the file describes; a plain box 3MF gives the same 12 faces as trimesh with lxml.
- Tests: `tests/test_addons.py` 13, `tests/test_tidy.py` +2. Whole suite 329 passed, 11 skipped; golden all inside
  their limits.

## Honesty ledger

- **Not reproduced:** why starting Unslice from its own launcher gave no tab on the user's laptop. Here it does
  (`TOSTEP_PLUGIN_PATH` route). Possible: the toolbox was already running (a second launch opens the running one, which
  was started without the variable). Not checked. The Install tab route doesn't depend on it.
- The 3MF fallback reads geometry only: no colours, materials, slicer settings or multiple plates. Bambu's
  "production extension" paths are followed; beam lattices, slices and displacement maps are not.
- The tidy rescue looks for `entry` in the manifest text and no `tostep.plugins.`; a strange manifest could fool it.
  At worst it is moved to `_old_files/` as before (never deleted).
- No sandbox: an add-on is Python with your rights, as before (SECURITY.md). The installer checks paths and size,
  not what the code does.
- Only tested on Linux.

## Second report (same day): Unslice 0.2.1-wip "installed, but no button"

Looked at the laptop's toolbox folder (read-only): Unslice 0.2.1-wip sat correctly in `plugins/unslice/`, and its
`web.py` had been compiled 1 min 44 s after the install, so a toolbox started after the install did load it.
The tab it adds is called **G-code → STEP**. Not known which of these it was: the browser still showing the page of
a toolbox started before the install (closing a browser tab does not stop the toolbox; only its Quit button or its
terminal window does), or the tab not being recognised by name. Added: a *Restart the toolbox now* button (re-starts
in place on the same address, page reloads; refused while a job runs; not on Windows), the tab's name in the install
message and the plug-in list, and a "not loaded yet: restart" flag. Measured: install → restart → tab present, same port.
Also found there: a whole Unslice repository folder at the toolbox's top level (`twooo step/unslice/`), harmless
(nothing scans it) but can be deleted, and the two hand-dropped copies in `_old_files/`.
