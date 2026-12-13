<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Handover: where the project stands (13 December 2026, 0.13.1-wip)

Written at the end of a long working session so the next one can start from this file instead of the chat.
What to build next: [TODO.md](../TODO.md). Everything below is in the CHANGELOG and the research notes in more detail.

## Version and checks

* **0.13.1-wip** (13 Dec 2026): browser out-of-memory fix (one engine per browser via Web Lock, engine stopped on pagehide, OpenCascade loaded first) and the STL → STEP mode pictures + lights on the web page. Real-browser memory behaviour still unverified here.
* **0.13.0-wip** (12 Dec 2026): browser hub + one page per tool (`docs/app/<tool>/index.html` written from `common/tool_page.html` by `tools/build_web_app.py`; list of tools and their downloads in `docs/app/tools.json`); shared `common/engine.js` (warning window with per-tool dependency table, download, worker), `common/worker.js`, `common/viewer.js` (desktop viewer), `common/tool.js`; `web_entry.describe/run/preview` for any web tool; Hardpoints left out; pyfqmr/mapbox-earcut wasm wheels built in publish.yml (untested). The real WebAssembly engine was run by Matthew (slow on battery); nothing else of it has been run here.
* **0.12.9-wip** (12 Dec 2026): Windows CI fix: `which node` -> `shutil.which` in tests/test_contract.py; `build_web_app.py --check` + CI step. From the artifact "Build fixes board" (entry twoo-step-cad-toolbox).
* **0.12.8-wip** (12 Dec 2026): browser build `docs/app/` (Pyodide + OCP.wasm, download warning with Yes/No and progress bar, service-worker cache, `web_entry.py`, rtree stand-in in `shims/`). The real engine in a browser has NOT been run (IN_THE_BROWSER.md). After editing core or mesh2step run `python3 tools/build_web_app.py` (a test fails while `docs/app/tostep.zip` is stale).
* **0.12.7-wip** (11 Dec 2026): dependency diet: `cadquery-ocp-novtk`, `core/pip_even_odd.py` instead of matplotlib (DEPENDENCY_DIET.md).
* **0.12.6-wip** (8 Dec 2026): golf-ball fix: `classic._stray_faces`, called from the round-trip `check` in `convert` after `_uncovered`; a round face read back from STEP away from the mesh (a sphere read back as the complement of its patch) is demoted to facets (GOLF_BALL.md).
* **0.12.5-wip** (8 Dec 2026): Unslice bug report: `[web] joins`, kind lists for tab-less plug-ins (`build_page` `home_tab`), `[bodies] list/filter/own` (`bodies.list_for/filter_for/offered`), CLI body flags only where they work, budget/sewing/scan honesty (BUG_REPORT_UNSLICE.md).
* **0.12.4-wip** (8 Dec 2026): bodies chosen before converting in every tool: `tostep/core/bodies.py` (`list_bodies`, `filter_file`), server `/api/bodies/start|state` and the job's `exclude`/`exclude_of` applied in `App._run` before the worker (scad2step excepted), app.js `bpMount`/`bpList`/`bpParams`, CLI `--list-bodies`/`--skip-body` in `run_plugin_command`; also fixed faceted multi-body `TopoDS::Solid` crash (BODIES_ALL_TOOLS.md).
* **0.12.3-wip** (6 Dec 2026): scad converter writes STL (`write_stl`, `formats`, `stl_quality`) and leaves bodies out (`scan_bodies`, `ordered_solids`, `exclude`, shape cache in the work folder); page "Bodies" card; CLI `--stl`, `--list-bodies`, `--skip-body` (OPENSCAD_STL_BODIES.md).
* **0.12.2-wip** (4 Dec 2026): OpenSCAD install options + AppImage extract-and-run + `scan_related` (OPENSCAD_SETUP.md). Needs a real-machine check on Linux/Mac.
* **0.12.1-wip** (3 Dec 2026): OpenSCAD "I have it" prompt + folder search (`scad2step_core.search_folder`, `app_folder`; bridge/web/tab). Untested on a real Mac/Windows.
* **0.12.0-wip** (1 Dec 2026): new plug-in `cad2step` (`tostep/plugins/cad2step/`, CAD_FORMATS.md): IGES, BREP, STEP re-save, .stpz/.gz to a clean
  STEP solid. Open: real-world IGES samples, colours/assemblies, a drop of IGES on the Convert tab.
* **0.11.9-wip** (1 Dec 2026): the experimental set (`docs/research/EXPERIMENTAL_SET.md`): `thread_mode` (`threads.py`), `turn_mode`
  (`ladder.looks_turned`, in `engines.convert`), tilted cones in `cones.py`; each asked about on the page, default "ask", CLI classic. Classic
  got the arc-fit, witness full-ring, warn-only volume (Quad, v2) and 5 x note fixes. Open: profile cut-points, helical thread surface.
* **0.11.8-wip** (1 Dec 2026): EXPERIMENTAL cone recognition (`cones.py`, `cone_mode`), asked about on the page
  like the scan question (Settings → Cones; CLI default classic). Full rings along x/y/z only. CONE_RECOGNITION.md.
  Golden 14/14; `tests/test_cones.py` 9 passed. Ranked fix list: OUTSTANDING_FIXES.md (next: guard in Quad/v2, 5×-tol warning).
* **0.11.7-wip** (1 Dec 2026): volume guard (warn by default, fallback opt-in), strict outlines (opt-in), cone in
  the golden set. The guard found a real cone bug (1.93 % light), not fixed. See VOLUME_GUARD.md.
* **0.11.6-wip** (30 Nov 2026): add-on plug-ins (`plugins/` folder, Install tab installer/updater,
  `plugins install`), .3mf without lxml, hand-dropped add-ons rescued. Checked with the real Unslice 0.2.0-wip zip.
  Test suite: see the 0.11.6 CHANGELOG entry. Not checked: Unslice's own launcher on the user's laptop.
* **0.11.5-wip** (29 Nov 2026): TODO batches A, B and C built. Checked on a 2-core cloud Linux machine: test suite
  **315 passed, 11 skipped** (skips need OpenSCAD or optional tools); golden benchmark: all cases inside their limits (the `cylinder` case tightened to 3–5 faces).
* Paper: `docs/research/SOLID_EVIDENCE.md` / `.pdf`, **v1.20** (D37–D40 added).
* Only one OCP (OpenCASCADE binding) version tested. No run yet on a real 7th-gen i3, Windows or macOS for the
  0.11.x work; **S99 not run with 0.11.5**; no real exported CAD STL tried on the slab route or the witness.

## What 0.11.5 added (newest first, one line each)

| Area | What | Note |
|---|---|---|
| Loft (option, off) | Douglas-Peucker section picker (`loft_picker = shape`): closer, more faces | LOFT_PICKER.md |
| Classic (on) | Cylinder witness: holes/bosses/fillets found from sections before the flat search; skips walls that blend into a round | CYLINDER_WITNESS.md |
| Ladder (on) | Slab route: prismatic parts as extruded slabs with true arcs; falls through if the deviation check fails | SLAB_ROUTE.md |
| Fix | Holes in Profile/Extrude faces were wound like outlines | SLAB_ROUTE.md |
| Alive | A line before every silent native step (estimate, and 5× for an old laptop) | BATCH_A.md |
| Robustness | Reductions stay closed (6/6 vs 3/6); "closed" checked as an STL; less memory on big meshes | BATCH_A.md |

Both "on" items stay within the tolerance (they choose better surfaces, they do not move the shape), so they are on
by default with an off switch each; the loft picker changes the loft, so it is opt-in.

## What 0.11.4 added (newest first, one line each)

| Area | What | Note |
|---|---|---|
| Options (off by default) | Surface texture skin over its peaks; clean ragged vents (flat walls only) | TEXTURE_AND_VENTS.md |
| Robustness | Mesher floor (no endless refining); hard stop for a stuck step (kill and redo as exact facets); sliver faces healed after sewing | OPENCASCADE_CLASHES.md, SLICE_STITCH.md §4b |
| Housekeeping | Stopped/failed jobs remove their half files, keep the log; leftover files from old versions moved aside | CHANGELOG |
| Speed | Slice big meshes, convert pieces side by side, stitch back | SLICE_STITCH.md |
| Bench only | Lofting stretches of a scan (not in the app) | LOFT_BENCH.md |
| Earlier 0.11.x | Edge-keeping scan smoothing, scan detection, Coons/quad patches, SolidCraft, cavities, seam lines, `Files/` project folders | CHANGELOG |

## The reference scan: S99 (soldering iron, 620,944 triangles)

Latest result on the author's laptop (i5 8th gen, on battery, sliced in 2): **479 s, 2,872 faces, one closed valid
solid, mean 0.0246 / max 0.206 mm from the scan, volume −0.19 %.** Piece 1 (grip side) takes about twice piece 2, so
one core sits idle ~200 s (to-do: cut by expected work). Its "texture" is scan noise (0.02–0.04 mm); its vents are
round-ended and soft-rimmed, so neither new option changes it much (to-do: round vent walls, rim denoise).

## OpenCASCADE facts that keep biting (OPENCASCADE_CLASHES.md)

Cannot be interrupted from Python (only another process can stop it); mostly single-threaded; tolerances only grow;
the mesher refines without end unless given a smallest size; a Boolean or repair can return a bad shape. Every OCC
call that can run long goes through a child process with a heartbeat.

## Rules the author has set (apply to every change)

* Must finish on a 7th-gen i3 (even 5× slower) and always show it is alive (progress / heartbeat).
* "Cheap" = light for the user's computer, or little code. Options that change geometry are opt-in and logged.
* Log everything: CHANGELOG entry + research note per change; update the SOLID_EVIDENCE PDF every release.
* Release = one zip for GitHub Desktop, small (~30 MB max), everything inside; regenerate RELEASE_FILES.txt
  (`python -m tostep.core.tidy --write-list`) before zipping.
* Measured numbers only, with an honesty ledger saying what was not tested.
