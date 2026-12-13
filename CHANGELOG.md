# Changelog

Newest first. The release notes are cut from the section whose heading starts with the version number.

## 0.13.1-wip — Browser: out-of-memory fix when moving between tools, and the STL → STEP mode pictures

Research note: `docs/research/IN_THE_BROWSER.md` (section "0.13.1: one engine at a time").

- **Fixed:** after one conversion, opening another tool (or STL → STEP again) failed with `Failed to load dynamic library OCP...so ... InternalError: out of memory`.
  The page you left (or a second tab) still held its engine, about 1 GB, so there was no room for a second copy of OpenCascade.
  Now: leaving a page stops its engine at once (`pagehide`); only one engine runs per browser at a time (a Web Lock), and a second page
  waits a few seconds for the first to close, then says plainly "Another Twoo page has the engine open ... close that tab"; an out-of-memory error is
  explained in words (close other tabs, reload). OpenCascade is also loaded first now, while memory is still in one piece, before NumPy/SciPy/etc.
- **Added:** the STL → STEP page keeps the desktop's mode buttons: Draft, Quick, Standard, Fine, each with its picture (grey mesh, blue result,
  flat faces exact, how far organic areas may sit off) and the red Load / green Quality lights. Same drawing code as the desktop tab.
- **Fixed:** small dependencies fetched again on every launch. The service worker now keeps any engine file (Pyodide, OCP wheel, PyPI wheel) the first time it is fetched, even if the download list missed it, so a second launch fetches nothing. (Loading from the cache into memory still takes a moment each launch; that is not a download.)
- **Tests:** mode pictures and lights; a second open page waits and then starts once the first is closed.

## 0.13.0-wip — The browser toolbox: one page per tool, each with its own download list, and a 3D preview

Research note: `docs/research/IN_THE_BROWSER.md` (section "0.13: every tool, its own page").

- **Changed:** `docs/app/` is now a hub (`app/`) with a tab bar, and every tool has its own page: `app/stl2step/`, `app/jetwash/`,
  `app/cad2step/`, `app/image2step/`, `app/scad2step/`. Each tab opens that tool's page. **Hardpoints stays desktop-only.**
- **Added: each tool's warning window lists what it installs** (Python runtime, NumPy, SciPy, OpenCascade, OpenCV, ...), the size
  of each part measured from the server, and which parts are already here because another tool downloaded them. Yes / No as before;
  No is remembered per tool. A tool whose parts are all here starts with no question at all.
- **Added: the 3D preview**, the desktop page's viewer (same colours: flat, round, smooth, kept facets), with Result / Original for
  mesh inputs, and touch: two fingers to move and pinch to zoom.
- **Added:** settings come from each plug-in's own manifest (Advanced folded away); STL → STEP keeps its preset buttons and
  starts on **Draft** in the browser. "Where the time went": engine start, the job, the preview, and the total.
- **Added:** a hint when the computer is on battery (battery saving made a test run several times slower).
- **Added:** OpenSCAD → STEP takes a **.csg** file in the browser (OpenSCAD: File → Export → Export as CSG); a .scad needs the
  OpenSCAD program, so the page says how to make the .csg instead.
- **Added (CI, untested):** the Publish workflow builds **pyfqmr** and **mapbox-earcut** for Pyodide with cibuildwheel and publishes
  them in `app/wheels/`. pyfqmr brings back mesh reduction in the browser, so Draft and Quick shrink big meshes before the slow fitting
  again. If the build fails the pages still publish and the tools run without it; the page shows "Speed-ups loaded: ..." when they load.
- **Fixed:** a new release now replaces the cached toolbox code (`tostep.zip?v=<version>`); before, the old copy would have been kept.
- **Tests:** `tests/test_web_app.py`: every web tool converts from the packed bundle with **only the libraries its page downloads**
  (the rest blocked, no threads, no processes); hub, per-tool warning (rows, sizes, already-here), download, presets, preview drawn
  in WebGL from a real STEP's preview data, second tool asks only for its own part, No per tool, removal.

## 0.12.9-wip — Windows CI fix (from the "Build fixes board")

- **Fixed:** the Windows leg of CI went red at "Contract tests (seconds)": `tests/test_contract.py`
  (`test_page_scripts_are_valid_javascript`) ran the Unix command `which node`, which Windows does not have, so it raised
  `FileNotFoundError` instead of skipping. It now uses `shutil.which("node")`. Found by reading the test (the board's diagnosis);
  Linux was already green and Windows was not run here, so if the leg is still red, the next failing step is the next thing to fix.
- **Added:** `python tools/build_web_app.py --check` (exit 1 when `docs/app/tostep.zip` is stale; line endings ignored so a Windows checkout
  passes) and a CI step that runs it, so the browser page can never ship an old converter. `tests/test_web_app.py` uses the same check.

## 0.12.8-wip — The toolbox in your browser (github.io), first build

Research note: `docs/research/IN_THE_BROWSER.md`. The page is `docs/app/` (published with the project page as `.../app/`).

- **Added:** a web app that runs the converter inside the browser tab (Python and OpenCascade as WebAssembly through Pyodide and
  OCP.wasm; nothing is uploaded). Drop an STL/OBJ/PLY/3MF, pick Draft / Quick / Standard / Fine, get a STEP file.
- **Added: the warning window.** Before anything is downloaded the page says it will download about 200 MB plus the libraries it
  depends on and use about 1 GB of disk, with **Yes, download** and **No**. Yes shows a progress bar (real bytes, speed, time left, Stop
  and Resume; a failed file is retried). No downloads nothing, is remembered, and offers the desktop version or "I changed my mind".
  A second visit asks nothing and downloads nothing (a service worker serves the kept copy, so it also starts offline);
  "Remove downloaded data" frees the space again.
- **Added:** `docs/app/shims/rtree/`, a small stand-in for the `rtree` package (needs a native library that does not exist in the
  browser). trimesh's nearest-point and ray searches need it; same answers as the real package on 3,000 points and 50 rays (0 differences).
- **Added:** `docs/app/web_entry.py` (the one function the page calls; says no to threads, psutil and the optional native modules up
  front), `tools/build_web_app.py` (packs `docs/app/tostep.zip`, 320 KB: core and mesh2step without the desktop-only parts).
- **Tests:** `tests/test_web_app.py`: dialog text, Yes with a monotonic progress bar and a filled cache, no second download, remove,
  No remembered, the bundle converting a cylinder with browser limits, the committed zip current, the rtree stand-in against the real one.
- **Not tested (cannot be, here):** the real engine in a browser. The build machine cannot reach the CDNs (jsDelivr, PyPI files, the
  OCP.wasm site). See the research note for what is assumed and the first things to check on a real page.
- Home page: "Try it in your browser" button.

## 0.12.7-wip — The "diet" (about half the download)

Research note: `docs/research/DEPENDENCY_DIET.md`.

- **Changed:** the OpenCascade package is now `cadquery-ocp-novtk` instead of `cadquery-ocp`. It is the same OpenCascade and the same
  Python module (`import OCP`), built without VTK, a 3D-viewer library of about 640 MB that nothing in the toolbox ever used.
  Measured on Linux x86-64: installed size about 1.54 GB -> 0.76 GB, download about 345 MB -> 186 MB. Same engine, so the same speed and the
  same results (the golden gate is unchanged). Windows and macOS sizes were not measured.
- **Fixed:** two places used `matplotlib` for one call (is this point inside this outline), but matplotlib was never listed. It only
  arrived because VTK pulled it in, so an install without VTK would have crashed there. It is now `tostep/core/pip_even_odd.py`, which
  gives the same answer as matplotlib for every point, including points exactly on an outline (2.6 million points compared, 0 differences).
  On the large grids of the classic fitter it is about 150 times faster (700 x 700 points, 7,448 outline points: 6.1 s -> 0.04 s).
- **Added:** `tests/test_pip_even_odd.py`, including a check that nothing in `tostep/` imports matplotlib.
- **Changed:** the start files remove an old `cadquery-ocp`, `vtk` and `matplotlib` from the private `runtime/` folder before installing,
  so an existing install gets smaller by itself on the next start (the first start after the update downloads about 190 MB once).
- **Changed:** CI also installs `manifold3d`, which the two thread tests need (they failed without it before this release too).

## 0.12.6-wip — The "golf ball" fix (tape dispenser)

Research note: `docs/research/GOLF_BALL.md` (paper D50, version 1.31).

- **Fixed:** a part with a rounded lip came out wrapped in a ball, below the top of the curved edge (the user's tape dispenser, 7,450
  triangles). The fitter found two sphere patches around the part's axis. Written to STEP and read back, a sphere face whose outline
  closes around the sphere's pole came back as the **whole sphere minus the patch** (two faces of 61,267 mm² for two patches of about
  300 mm²). It was closed, valid, drawable and covered the mesh, so every check passed; only the volume check noticed (+2,401 %, inside
  out) and it only warned.
- **New round-trip check (`_stray_faces`):** every curved face read back is sampled and measured against the mesh; a face that lies away
  from it is blamed on its region, which becomes exact facets, like the other round-trip failures. Result on the file: volume +0.06 %
  (was +2,401 %), 9 faces rebuilt as facets, no ball. Cost: one more pass over the faces of the read-back shape (about 1 to 3 s here).
- Not reproduced exactly: the log sent used the Ladder engine and kept the plain fitter's 325-face result; here the Ladder engine gave
  701 faces and no ball. The default engine gave the ball and is the one reproduced and fixed. The check is shared by every fitter route.
- Test: `StrayFaces` in `tests/test_bodies_all_tools.py` (a whole-sphere face is caught against a cap mesh; the cap itself is not).

## 0.12.5-wip — Bug report from building Unslice (seven issues)

From the artifact "Twoo STEP bug report" (Unslice 0.2.9–0.3.1 against 0.12.4).

- **1 (reproduced, High) Tab-less plug-ins left out of the page's kind lists.** A plug-in with a kind but no `[web]` tab now gets
  `KIND_TAB`, `KIND_NAME`, `NO_ORIG` and `NO_PREVIEW` entries through its `joins` tab or the tab of what it `requires`; the viewer is no
  longer opened on an `.stl`/`.json` result, and the queue's *Show* goes to the right tab.
- **4 `[web] joins = "<tab>"`:** a helper plug-in can belong to another plug-in's tab (no button, no fragment; optional script/style).
- **3 `[bodies]` manifest section:** `list` and `filter` (`module:function`) let a plug-in bring its own idea of a body; `own = true`
  replaces the hard-coded `scad2step` special case in the server (the OpenSCAD manifest now says it).
- **2 `--list-bodies` / `--skip-body`** are offered only where they can work (mesh/CAD inputs, or the plug-in's own hooks).
- **5 Time budget:** the log now says at the start, and when the budget is reached, that it limits the fitting passes only (face
  building and sewing follow and are not counted). *Not changed:* counting sewing against the budget.
- **6 Sewing estimate:** above 20,000 faces the estimate grows with the cube (6.7 s at 20,480 faces as measured; 75 s at 45,785, was 29 s)
  and the line no longer says "it has not hung" there; it says sewing can take several times longer and is still working.
- **7 Scan classification:** dropping a few specks (under 1 % of the triangles) from a closed mesh no longer counts as scan evidence,
  so a plug-in's printed part is not denoised as a scan. Holes, non-manifold edges or a larger clean-up still do.
- Tests: `tests/test_bodies_all_tools.py` (NoTabPlugins, FitterHonesty). Docs: `docs/PLUGIN_CONTRACT.md`.

## 0.12.4-wip — Choose bodies before converting, in every tool

Research note: `docs/research/BODIES_ALL_TOOLS.md` (paper D48, version 1.29).

- **Bodies card on the Convert, CAD and Jetwash tabs**: "List the bodies…" looks at the file (no conversion, no repair: 0.2 s for 82,000 triangles, 0.7 s for 246,000 in 12 bodies), shows every separate body as a small shaded picture with size, volume, faces and a tick box. Unticked bodies are left out of the **input** before the tool starts, so every tool (and any add-on) simply gets a smaller job.
- Meshes: a body is a connected piece of surface. CAD (STEP, IGES, BREP): a body is a solid (surface models: shells). Same numbering as the OpenSCAD tab. A list from another file, or a file that changed since it was listed, is refused with a sentence; unticking everything is refused.
- Command line for `convert`, `cad`, `wash`: `--list-bodies`, `--skip-body N`.
- **Fixed (older bug):** a mesh with two or more separate bodies stopped in faceted mode with `TopoDS::Solid`; the solid fixer's compound is now unpacked.
- Tests: `tests/test_bodies_all_tools.py` (13); the page driven in Chromium on three tabs.

## 0.12.3-wip — OpenSCAD converter: STL out, and leave bodies out

Research note: `docs/research/OPENSCAD_STL_BODIES.md` (paper D47, version 1.28).

- **STL output** (page: "Write: STEP / STL / STEP and STL" and an STL detail menu; command line `--stl`, `--stl-only`, `--stl-quality draft|normal|fine`). Cut from the exact model's true surfaces at 0.1 / 0.02 / 0.005 mm, binary, closed. An STL-only job keeps no STEP in the output folder.
- **Choose bodies**: "List the bodies…" builds the model and shows every separate body as a small shaded picture with size, volume, faces and a tick box; unticked bodies are left out of the STEP and the STL. Numbered left to right, front to back, bottom to top. Command line `--list-bodies` and `--skip-body N`. The model is built once for listing and converting; a change makes the list out of date and the page says so.
- Server: an STL written beside the STEP is saved next to it, offered as "Download the STL"; the job status carries `stl_saved`.
- Tests: `tests/test_scad_stl_bodies.py` (6) and two in `tests/test_tabs.py`. Not tested with a real OpenSCAD or a slicer.

## 0.12.2-wip — OpenSCAD: install it, make an AppImage start, find the other .scad files a model needs

Research note: `docs/research/OPENSCAD_SETUP.md`.

- **AppImage that would not start (Linux):** every OpenSCAD run now sets `APPIMAGE_EXTRACT_AND_RUN=1` (no FUSE needed); a missing execute bit is fixed; a failure says why in one sentence; pointing at a folder searches inside it.
- **Install buttons** on the "OpenSCAD isn't where the app can see it" prompt: Flatpak for me only, AppImage into the Twoo STEP folder (both no password), system package through pkexec (the system asks for the admin password, this app never sees it; not offered on immutable Linux), Homebrew, winget, or just open the download page.
- **Models that need other models:** `use`/`include` chains are followed (strip_easy → strip → pins), missing ones are looked for nearby, and files that define modules the model calls without `use` are loaded automatically. The page lists found and missing files; several files can be dropped together; the model is picked as the one nothing else uses. Switch: "Find the other .scad files this model needs" (on by default).
- Tests: `tests/test_scad_related.py` (9). Not tested with a real OpenSCAD (none reachable here).

## 0.12.1-wip — OpenSCAD: find it, or be told where to put it (all platforms)

- When OpenSCAD can't be seen, the SCAD tab now shows a prompt: put OpenSCAD in the Twoo STEP folder (anywhere inside it), with an
  **Open the Twoo STEP folder** button and an **I have it** button. "I have it" searches that folder and every folder below it
  (an `OpenSCAD*.app` on a Mac, `openscad.com`/`openscad.exe` on Windows, an `OpenSCAD*.AppImage` or `openscad` on Linux), only accepts a copy
  that really starts, and remembers it. It explains what it found otherwise (an installer .dmg, a zip still packed, a copy that won't start).
- Mac: also looks in Downloads/Desktop, Homebrew (`/opt/homebrew`, `/usr/local`) and asks Spotlight; "Open in OpenSCAD" uses `open -a`.
  If macOS blocks a downloaded app the prompt says how to allow it (right-click, Open). The app does not strip macOS's quarantine flag itself.
- Tests: 3 more in `tests/test_cad2step.py`. Not tested on a real Mac or Windows PC (no machine here): the Mac paths follow OpenSCAD's own layout.

## 0.12.0-wip — CAD to STEP: IGES, BREP and wrapped STEP files

Built and tested 1 December 2026. Research note: `docs/research/CAD_FORMATS.md`.

- **New plug-in `cad2step`** (tab "CAD → STEP", `tostep cad in.igs [out.step]`, `--no-solid`, `--no-repair`, `--sew-tolerance`): reads IGES
  (.igs, .iges), OpenCASCADE BREP (.brep), STEP (.stp, .step, .p21) and wrapped STEP (.stpz, .gz); repairs; sews loose surfaces into a
  solid when they close up; writes STEP AP214 in mm. Status: experimental. Type is decided by content, then by name.
- Proprietary formats (SAT, Parasolid, SolidWorks, Inventor, CATIA, Fusion, Rhino, DWG) are refused with one plain sentence: save STEP or IGES from their program.
- Tests: `tests/test_cad2step.py` (10); contract test lists six built-in plug-ins. Not yet: colours and assemblies, real-world IGES from other CAD programs.

## 0.11.9-wip — the experimental set: tilted cones, thread handling, a turned-part route

Built and tested 1 December 2026. Research note: `docs/research/EXPERIMENTAL_SET.md`. Rule: low-risk fixes in Classic, the rest opt-in
with Classic as the fallback, asked about on the page like scans and cones.

- **Classic fixes (no opt-in):** arc fit must hug its boundary and the cylinder witness takes only full rings (a rounded plate with a
  hole: facets before, 11 faces now); volume check (warn only) also in Quad patches and v2; the worst-point note from 5 x tol.
- **EXPERIMENTAL, tilted cones:** `cone_mode` experimental now also finds cones on a slanted axis (13 to 9 faces on a tilted countersink).
- **EXPERIMENTAL, thread handling** (`threads.py`, `thread_mode`, `--thread-mode`, Settings → Screw threads, page question): a thread is found
  from the steady walk of the radial bump up the part; the threaded stretch is kept as exact facets. Classic only logs that a thread was seen.
  38 s on the test rod against 1,070 s for Classic in the same session (noisy: other jobs ran); no helical surface yet.
- **EXPERIMENTAL, turned-part route** (`turn_mode`, `--turn-mode`, Settings → Turned parts, page question on the Classic engine): torus 56 NURBS in
  30 s becomes 9 faces in 7 s.
- Tests: `tests/test_experimental_set.py` (10). Golden: `torus-classic`, `torus-turned` (16 cases). Not built: lathe profile cut-points.

## 0.11.8-wip — EXPERIMENTAL cone recognition, asked about like a scan

Built and tested 1 December 2026. Research note: `docs/research/CONE_RECOGNITION.md` (after `OUTSTANDING_FIXES.md`).

- **New, EXPERIMENTAL: cone recognition** (`cones.py`; `cone_mode` classic / experimental / ask; `--cone-mode`).
  Full-ring cones (countersinks, chamfers on holes and shafts, frustums, cones) found from facet bands along x, y or z
  and written as true cones. Countersunk plate 103 → 8 faces; frustum 98 → 3; 45° chamfers were spheres, now cones;
  a cone to its tip passes the volume check (was 1.93 % light). The real overhang test, knob, torus, sphere: unchanged.
- **The page asks**, like the 3D-scan question: when full-ring cones are found before a surface conversion, "Cones:
  classic or experimental?" with what was found. Settings → Cones (default: ask me). The CLI defaults to classic.
- Partial bands (under 300°) are left to Classic: accepting them split faces on the overhang test (227 → 239).
- Tests: `tests/test_cones.py` (9). Golden: `frustum-cones`, `chamfer-cones`, `cone-cones` (14 cases, all pass).
- Blindspot suite (`tools/blindspots.py`, `docs/research/BLINDSPOTS.md`, 3 timed runs each): a threaded rod is 45-80 s, 640
  facet regions, 5.2 x tol on every engine; Classic leaves 6 faces of a hollow housing as facets (Staged: clean 28 faces);
  tilted cones stay NURBS; a spur gear is fine. No converter change.
- Tools: `tools/cad_features.py` (CAD-style test parts), `tools/guard_matrix.py` gains a `cones` setting.

## 0.11.7-wip — volume guard and strict outlines (lessons from Unslice)

Built and tested 1 December 2026. Research note: `docs/research/VOLUME_GUARD.md`.

- **New: volume guard** (`volume_guard`: warn / fallback / off; `--volume-guard`; Settings → Volume check).
  After a surface conversion of a closed mesh, the solid's signed volume is compared with the mesh's, allowing
  2 × tolerance × surface area + 0.2 %. Inside-out solids are reported too (`abs()` used to hide them).
  - warn (default): a log line and a "Volume check" line in the result; the STEP is kept.
  - fallback: write the exact faceted solid instead.

  Cost 0.007–0.042 s. No false alarms on the golden set, the overhang test or the knob.
- **Found by it: a 96-section cone comes out 1.93 % light** from Classic, Standard and Quick (lathe route,
  10 NURBS faces, 0.235 mm off). Not fixed yet (TODO). Golden cases `cone-guard` (the guard falls back:
  97 faces, 0.0000 mm) and `cone-observe` (today's result, loose limits) record it.
- **New, opt-in: strict outlines** (`strict_outlines`; `--strict-outlines`; Settings → Keep sharp corners in
  outlines, and Extrude → Keep sharp corners). A smooth outline must follow the traced loop both ways:
  - traced points within tol;
  - chord middles within tol plus their own sag (corners get none);
  - no overshoot.

  A loop that fails is kept as straight segments. In the slab route, a slab whose volume misses its section is
  rebuilt that way instead of the whole route being dropped. On 101 synthetic loops it kept true circles (even a
  coarse 24-gon) and rejected 7 kinked letter shapes that strayed 0.05–0.15 mm. Not yet seen to change a real file
  in the toolbox.
- Tests: `tests/test_volume_guard.py` (10). Golden: 2 cone cases.
- Placement tests (1 Dec 2026, `tools/guard_matrix.py`, `docs/research/LADDER_PLACEMENT.md`): guard and strict outlines change nothing
  on the overhang file, knob or made parts (no false alarms, time within 1 s). A frustum is 98 faces (no cone primitive); a true cone
  is 1.93 % light. Decision: guard stays default warn, strict stays opt-in.
- Outstanding fixes researched and ranked (`docs/research/OUTSTANDING_FIXES.md`, `tools/cad_features.py`): a countersunk hole
  is 103 faces and 45° chamfers come out as spheres on every engine; cause traced to the lathe finder on coarse meshes.
  Next: a cone witness, the guard in Quad/v2, a worst-point warning. No converter code changed.

## 0.11.6-wip — install and update add-on plug-ins from the Install tab, .3mf without lxml

Built and tested 30 November 2026 after a report: a .3mf failed with "No module named 'lxml'", and Unslice did not
get a tab, whether copied into the plug-in folder or started from its own launcher.

- **Fixed: .3mf files without lxml** (`tostep/core/threemf.py`). trimesh reads 3MF only with lxml, which the
  portable Python did not have. A small reader on the standard library now takes over when lxml is missing:
  meshes, components in other model files (Bambu/Orca projects keep them in `3D/Objects/`) and every transform.
  A Bambu-style project with two components in another file: 24 faces, 800 mm³, the right place on the plate.
  `lxml` is also added to requirements.txt, so a fresh install has it anyway.
- **New: add-on plug-ins have a home, `plugins/` in the toolbox folder.** It is scanned at start-up like the
  built-ins, and the toolbox's tidy-up and updates never touch it.
- **New: Install tab → "Install or update a plug-in (.zip)…"** (and `run_tostep.py plugins install <zip or folder>
  [--force]`; `tostep/core/addons.py`). It finds the plug-in inside the zip (a whole repository zip is fine), and:
  installs it if new; replaces an older or same version; refuses an older version over a newer one unless "allow
  going back" is ticked; refuses a built-in's id, a broken manifest, a zip with paths that climb out of it or that
  unpacks past 500 MB. The old folder is moved aside before the new one goes in, and put back if the swap fails.
  The card also lists every plug-in, where it came from and why one cannot be used. Restart the toolbox to see a new tab.
- **Fixed: an add-on copied into `tostep/plugins/` by hand.** Two things went wrong: it was imported as
  `tostep.plugins.unslice` instead of `unslice` (so "No module named 'unslice'"), and the start-up tidy-up treats
  unknown files in the code folder as leftovers from an older version and moves them into `_old_files/`. Now such
  a folder is imported by its own name, and the tidy-up moves it into `plugins/` instead of `_old_files/`.
- Checked with the real Unslice 0.2.0-wip zip: installed from the CLI and through the web route, listed as
  "installed in the toolbox's plugins folder", its G-code → STEP tab is on the page, and
  `block-with-hole_cura.gcode` came out as one slab (1 hole, loops fitted with arcs), STEP + STL (268 triangles) in 22 s on the 2-core cloud machine.
- **New: "Restart the toolbox now"** appears after an install (Linux/macOS; `/api/restart`). The toolbox starts
  itself again at the same address and the page reloads with the new tab. Refused while a job runs. Found from the
  second report (Unslice 0.2.1-wip "installed but no button"): on the user's laptop the add-on was installed in the
  right place and was imported at the next start. Most likely the browser was still on the old page, or the tab
  was not recognised: it is called **G-code → STEP**, not "Unslice". So the install message and the plug-in list now
  name the tab, the list flags a tab "not loaded yet: restart", and say that closing only the browser tab does not
  stop the toolbox (the terminal window does). Measured here: install, restart, the page has the tab, same port.
- **Fixed: the 3D preview showed a designed triangle as a "facet".** Reported on overhang test.3mf: the
  recessed triangle inside the "4" was dark in the preview ("1 facet triangles") although the STEP had no faceted
  regions; it is one exact flat face with its three walls. The preview called every flat face with three straight
  edges a facet. Now it does only when that triangle shares an edge with another such triangle (kept mesh triangles
  come in patches). Checked: the user's STEP now shows 95 flat, 0 facets; a 320-triangle faceted sphere still shows
  320 facets. Only the preview's colours changed; the STEP never had the problem. `tests/test_preview3d.py` (2).
- Tests: `tests/test_addons.py` (14), two more in `tests/test_tidy.py`.
- Not checked: why Unslice's own launcher (which sets `TOSTEP_PLUGIN_PATH`) gave no tab on your laptop. It does
  here. The Install tab route above does not depend on it.

## 0.11.5-wip — prismatic parts as slabs, holes found from sections, reductions that stay closed, a line before every silent step

Built and tested 29 November 2026 from [TODO.md](TODO.md) batches A to C (2-core cloud Linux, synthetic CAD-style
meshes and the golden set; **not yet run on S99, a real exported CAD STL or a 7th-gen i3**).

- **New: the slab route** (Ladder engine: Quick, Draft, and Standard when Quad patches does not take the part;
  `slabs.py`, docs/research/SLAB_ROUTE.md). A part whose every facet is flat to one axis or square to it is cut
  into slabs between its flat levels, each drawn with true lines, arcs and circles, extruded, fused and merged,
  and kept only if it passes the usual two-way deviation check; otherwise the part goes on as before. A block with
  a 64-segment hole: **58 faces (19 NURBS) → 7** (6 flat, 1 cylinder), 1.0 → 0.3 s; a 64-segment cylinder 130 → 3.
  Never on scans or curved parts. On by default (it stays within the tolerance); off: Advanced *Slab route*,
  `--no-slabs`, `TOSTEP_SLABS=0`.
- **New: round walls found from sections** (Classic, all presets; `witness.py`, docs/research/CYLINDER_WITNESS.md).
  Before the flat-face search, three cross-sections per axis find the holes, bosses and fillets, and their long thin
  facets go to the cylinder fitter instead of becoming flat strips. Block with hole 58 → **7** faces, cylinder 130 →
  **3**, box with filleted edges 52 → **10**; sphere, slot plate, bracket and the golden knob unchanged. Golden
  `cylinder` case 98 → 3 faces. Four checks keep lookalikes out (spheres, a torus's edge row, a wall that blends
  into a round): each came from a failure on the way, written up in the note. On by default (stays within the
  tolerance); off: Advanced *Cylinder witness*, `--no-cyl-witness`, `TOSTEP_CYL_WITNESS=0`.
- **New, optional (off by default): a Douglas-Peucker section picker for Loft** (`loft_picker = shape`,
  `--loft-picker shape`; docs/research/LOFT_PICKER.md). Sections where a straight run on size and centre would
  miss by over 0.02 mm, up to 24. Mean distance from the mesh: knob 0.166 → 0.048 mm, vase 0.211 → 0.071 mm, a cone
  needs 2 sections instead of 5; but more faces (knob 9 → 25, filleted block 18 → 78), so it is your choice.
- **Fixed: a hole in a Profile / Extrude face was wound like its outline**, so the face measured outline + hole and
  failed the geometry check (`profile2d._face`; found building the slab route). Holes are now oriented properly.
- **New: a line before every step that goes quiet** (pyfqmr reduction, sewing, face merging, fuse; `meshnp.silent`):
  "silent until it ends, about 8 s on a recent computer, up to 38 s on an old laptop — it has not hung". Only for
  steps expected to take 3 s or more; rates measured (pyfqmr ~400,000 triangles/s, unify ~25,000 faces/s, sewing
  grows faster than linear); the fuse rate is a guess.
- **Fixed: a mesh reduction could open a closed mesh**, and Guesstimate then stopped reducing. The rebuild after
  pyfqmr no longer uses a rounded-grid merge: doubled faces are dropped in pairs and only float32-identical vertices
  joined (`meshnp.clean_reduced`). Six noisy test reductions: 6 of 6 stay closed (3 of 6 before); a T-part that
  Guesstimate could not reduce at all now goes 252,996 → 15,810 triangles; a noisy sphere 81,920 → 10,240 (was
  40,960). docs/research/BATCH_A.md.
- **"Closed" is now checked as an STL reader will see it** (float32 positions joined): the hardpoint STL log says
  whether it is closed as an STL; a sliced piece that is not is refused before a worker gets it.
- **Less memory on big meshes**: trimesh's caches dropped before smoothing and reduction; on a short-memory computer
  (Potato profile, `TOSTEP_LOW_MEMORY=1`, or a mesh needing over a quarter of free RAM) a NumPy loader is used. A
  1.3 M-triangle scan's load peak 1,957 → 1,320 MB; a 2.6 M-triangle scan's preparation 4,053 → 2,972 MB (2,618 MB
  low-memory). Sliced jobs count triangles from the STL header and measure volume without a second mesh.
- Tests: `test_batch_a.py`, `test_slabs.py`, `test_witness.py`, `test_loft_picker.py` (29 new). Paper v1.20.

## 0.11.4-wip — edge-keeping smoothing for scans, a better "is it a scan?" test, a question before a scan is converted, two bugs the benchmarks found

- **Tidy-up and planning (29 November 2026). No change to how parts are converted.**
  - **Fixed: the 25 November zip left `texture.py` off `RELEASE_FILES.txt`.** That list tells the leftover clean-up
    which files belong to the release. Anything under `tostep/` that is not on it is moved into `_old_files/` at
    start-up, so `texture.py` would have been moved there, and the texture option would then have failed when
    switched on. Also missing: its tests, TEXTURE_AND_VENTS.md and its picture. The list is rewritten, and the new
    `tests/test_release_list.py` fails if any file of the release is missing from it.
  - **New: [TODO.md](TODO.md)**, the build order for the next work. Batch A (small, low risk): a log line before
    every silent native step, a mesh reduction that stays closed, "closed" checked after an STL round trip, and
    NumPy checks and an STL writer instead of a second big mesh object. Batch B: the slab route for prismatic
    parts. Batch C: a cylinder found from sections, and a Douglas-Peucker section picker for Loft. It also lists
    the items still open from November (round vent walls, rim denoise, cutting sliced jobs by work, loft
    integration, memory-aware slicing).
  - **New: [docs/research/LESSONS_FROM_UNSLICE.md](docs/research/LESSONS_FROM_UNSLICE.md)**, the research behind
    batches A to C, measured while building Unslice (synthetic meshes, not yet tried in the toolbox).
  - **New: [docs/HANDOVER.md](docs/HANDOVER.md)**, where the project stands, so the next session starts from a
    file, not a chat.
  - SOLID_EVIDENCE paper v1.19 (no new method; section 4 lists the two newest notes).
  - Checked: test suite 294 passed, 2 skipped (OpenSCAD not installed); golden benchmark all inside limits.

- **New, optional (Advanced, both off by default): surface texture and ragged vents** (asked for on 25 November 2026 after the S99 grip's slight "Glock grip" texture and messy vents; docs/research/TEXTURE_AND_VENTS.md).
  - **Surface texture: Cover it, over its peaks** (`texture = peaks`, `--texture peaks`; `texture.py`). The texture is found first: windows 1.5 mm across, with 4 or more bumps spread both ways, at least half the tolerance deep, then shrunk and grown by one window so rims, edges and seam lines drop out. It is then covered with a smooth skin at the mean height of its peaks, so the outside size is kept and the valleys are filled. The log says how deep they were. On a synthetic grip (0.3 mm stipple, a vent beside it): **18,128 faces / 612 s become 132 faces / 175 s**, no original point outside the STEP (texture off cut the peaks by up to 0.078 mm), and the vent is left untouched. *Through its middle* (`mean`) puts the skin at the average height instead. **On S99 it correctly finds nothing to do**: its texture is 0.02 to 0.04 mm deep, under half its 0.082 mm tolerance, so the fitter had already averaged it (that is the 0.19 % volume shortfall). A sliced job covers the texture once, on the whole part, before the cut.
  - **Clean ragged vents** (`clean_vents`, `--clean-vents`; `classic.find_vent_walls`). After the normal flat-face search, a second search on what it left over takes walls with sharp edges nearly all round, judged by distance only, and makes them flat within 3 times the tolerance. Fillets, cylinders and freeform areas are never taken, and nothing the first search found changes. A pocket with 0.01 or 0.02 mm of wobble goes from 0 % flat to 100 % or 99 %; at 0.04 mm it is left alone. On S99 sliced in 2: two walls made flat (17 and 46 mm², points moved up to 0.245 mm), one closed valid solid, mean 0.0227 / max 0.196 mm against 0.0234 / 0.206 off. The face count fell from 4,426 to 2,843, but piece 1 varies that much from run to run, so this is not a measured gain from the switch.
  - Tests `tests/test_texture.py`, `tests/test_clean_vents.py`.

- **Fixed: a sliced S99 stuck at 88 % for over 30 minutes on one core** (reported 24 November 2026, an 8th-gen i5: piece 2 done in 150 s, piece 1 never finished, the laptop hot throughout). Reproduced here: one lathe face of 15 mm², trimmed by 172 short edges, sent OpenCASCADE's mesher into refining without end during the "can every face be drawn" check. Every place the app meshes a shape now sets a smallest element of twice the deflection (`classic.mesh_shape`): that face meshes in 0.2 s, the deviation measured on a normal S99 piece is unchanged (mean 0.0224 against 0.0225 mm; half the deflection still hung, and switching off the mesher's surface control read 3 times worse), and the mesher now spreads over several cores where it can. The sliced S99 job now finishes: 385 s here on 2 cores, one closed valid solid, mean 0.018 mm from the scan. **Then, the same run's second fault, also fixed:** piece 1's freeform surfaces did not survive being written to the file and read back, so the whole piece fell back to exact facets (9,474 faces). One face was to blame: a needle-shaped patch along the cut, 6.9 mm long and 0.005 mm wide (0.01 mm²), whose edges carried tolerances of 0.04 mm after sewing, wider than the face itself, so the file read back with it invalid; no region could be blamed, so the repair loop gave up. Such tiny invalid faces (under 5 x tolerance² in area, up to 20) are now removed and the rest sewn again (`_heal_tiny_invalid`, up to 4 rounds, solid and volume checked: volume changed 0.001 %). The sliced S99 now ends at **4,426 faces (605 NURBS, 15 round, 298 facet regions; was 10,171), 324 s here on 2 cores, one closed valid solid, mean 0.023 mm from the scan.** The log now says why a round trip failed (open edges, invalid face kinds). Test `tests/test_runaway_mesh.py` meshes the very face, in a child process with a time limit.
- **New: a stopped or failed job cleans up after itself.** A result only ever reaches `Files/` when a job finishes, so there was never a half file there; but the unfinished STEP in the app's working folder and, for a sliced job, the pieces in the system temp folder were left behind. They are now removed when a job is stopped or fails (its log is kept beside the result as before), and leftovers older than 3 hours are cleared when the app starts. Sliced pieces now live under the working folder. Tests `tests/test_purge.py`.

- **New: a hard stop for a step that never ends** (`tostep/core/hardstep.py`, tests `tests/test_hard_step.py`). OpenCASCADE cannot be interrupted from inside Python, so the time ceiling never fires while it is stuck. The app now reads a conversion's own heartbeat ("still checking the solid (11:16 in this step)") from outside: a check, measure or write step over 8 minutes, or any other step over 30, is killed and that part is converted again as an exact faceted solid (a sliced job does this per piece). `TOSTEP_HARD_STEP` (seconds) overrides. **Audit:** every per-face OpenCASCADE call the app makes was timed on all 1,467 faces of the S99 piece that hung: only the mesher could run away. Write-up: `docs/research/OPENCASCADE_CLASHES.md`.
- **Bench (not in the app yet): lofting stretches of a scan** (`tools/loft_bench/`, LOFT_BENCH.md). Slice every 0.25 mm, describe each slice as a radius at 192 angles, smooth along the length, keep only 8 to 13 slices per stretch, loft. On S99's grip: two stretches found, **187 faces become 3** at 0.027 mm mean deviation from the scan (worst 0.195 mm), 5.7 s; the pocket with straight walls and the collar are refused and left to the patches; round stretches were already 3 faces from the lathe step. Not wired into the conversion.

- **Slice big meshes, convert the pieces side by side, stitch them back** (`splitrun.py`). For meshes of 400,000 triangles or more the web page offers *Slice it / Convert it whole (Classic)* (in the scan dialog, or alone), and Advanced has *Slice big meshes* and *Pieces at a time* (`--split`, `--split-parallel`). Flat cuts across the longest axis at the quietest places near equal shares of the triangles, each piece capped closed, each converted in its own process with the tolerance and the scan answer decided once for the whole part, the cap faces taken off and the rest sewn across the cuts (then flat faces and cylinders merged again). **A slow computer (two cores or fewer, under 6 GB, the Potato profile) converts one piece at a time**, so nothing stalls. A piece dies with the job that started it; a failure falls back to converting the mesh whole. Bench: a bar with three organic bands cut through their middles and four alignment bosses (`tools/slicebench.py`, `--quick`, `--parallel 1`): 402 s whole, 349 s one piece at a time, 226 s two at a time on two cores, one closed valid solid, bosses 0.015 to 0.09 mm from where they should be. docs/research/SLICE_STITCH.md. Choosing "scan" now treats a mesh of 20,000 triangles or more as one (a piece of a sliced scan is smaller than a whole one).

- **Fixed: the sliced S99 would not sew back together, and took longer than converting it whole** (reported 20 November 2026: 669 s against 428 s, "the pieces would not sew into one solid; they are written as separate solids", though the preview no longer missed walls). Three causes, all fixed:
  1. **Each piece re-ran the scan preparation on its own.** The light Taubin denoise moves the fresh cut edge along the axis, the two sides in opposite directions (measured on the bench bar: -0.23 mm on one side, +0.28 mm on the other), so the sides no longer met within the sewing tolerance. A scan is now denoised and reduced **once, as a whole, before it is cut**; the pieces only get the edge-keeping smoothing, with the points in the cut plane pinned.
  2. **Each piece got the whole part's 150,000-triangle budget**, so two pieces did twice the fitting work. The reduction now happens before the cut, so the pieces share it.
  3. **The cap test missed tiny tilted facets on the cut.** It wanted a flat face facing along the axis to 0.999; facets of a fraction of a square millimetre whose corners had shifted a few thousandths of a millimetre point all ways, stayed on and blocked the seam. Any face whose corners (and, for a curved one, its surface) lie within the tolerance of the cut plane now counts.
  4. **On the real S99, after 1 to 3, sewing still left one thin gap on the cut**: one piece had fitted a stretch of the cut outline as a 13.5 mm straight edge, the other followed the curve, 0.26 mm apart. A gap left after sewing that lies entirely in a cut plane is now **closed with a flat face** bounded by it (a hole anywhere else is never papered over).
  **Real S99, sliced into 2, 2 at a time, here on 2 cores: 454 s (the conversion; the author's laptop took 669 s before), one closed valid solid** (still sealed after writing and re-reading the STEP), volume 17,848.5 mm³ against the scan's 17,834.4 (+0.08 %), deviation from the raw scan mean 0.018 mm; within 2 mm of the seam mean 0.018 and worst 0.14 mm, the same as elsewhere (the worst point, 0.55 mm on the rendered surface, is 74 mm from the cut, in a piece's own freeform fit).
  Sewing is tried at 2.5 and 6 times the tolerance (no longer 15), each with the flat filler, and then **a Boolean union of the closed pieces** with a fuzzy tolerance; only if that fails too are the pieces written separately. Bench in scan mode (40,500 triangles, 4 pieces, 2 at a time, 2 cores): one closed valid solid, 287 s, the four bosses 0.044 to 0.078 mm from where they belong (before: the same bar in scan mode did not sew).
- **Checked: slicing leaves clean CAD alone, and two CAD problems it had are fixed.** A dense CAD box (376,832 triangles) sliced gives the same 6 faces and zero deviation as whole; a dense cylinder (539,874) 3 faces as whole, with no scan step in either log. Found: (1) the halves of a cylinder cut in two were merged but the merged face failed the geometry check, so the stitch kept 4 faces; a shape fix after the merge now makes it valid (3 faces). (2) **A coarse cylinder sliced with Classic came out as 75 faces against 3**: the cut adds many short edges along each piece's rim and Classic's flat-face test counts border edges, so the facet rows looked half sharp. Pieces of a CAD mesh now use the border-length rule (`plane_rule = length`): exact surfaces only (the cylinder may keep a seam at the cut on such a coarse mesh). (3) **Each piece judged sizes against itself** (sharp-edge angle 10 to 12° in the pieces against 11° whole; the flat-face search's size-relative rules half as strict), so on the bench bar the pieces found 2 of 15 round boss walls and the clean bands came out 0.239 mm worst against 0.186 whole: pieces of a CAD mesh now measure against the whole part, and Classic pieces use the whole part's sharp-edge angle (sliced 0.159 mm worst, 0.0018 mean, whole 0.186 and 0.0028). The bench's measuring points are now seeded (unseeded, the worst point moved 0.214 to 0.242 mm between identical runs). The face counts in a sliced report now come from the stitched solid. Also: the automatic scan test calls the real S99 *not a scan* (1.17° of random tilt, the line is 2°), so none of the scan rules reach a CAD mesh unless you answer "yes, it's a scan" (SCAN_EDGES.md section 7a).
- **Fixed: a sealed cavity came out filled in, as a second solid** (CAVITIES_AND_CAD_SEAMS.md). Until now only outside surfaces had been tried. A bore that runs through was fine, but a sealed cavity is a second closed surface inside the first, and every closed surface became a solid of its own: a hollow box came out as two solids, +67 % volume; sliced, the cavity was lost; and a cut through a cavity could not be capped. Now (`voids.py`, applied whenever a STEP is written, every engine) nesting depth decides, as a slicer reads it: inside one solid is a cavity, inside a cavity is material again; cavities are cut out of the solid round them (one solid with an inner shell, volume checked to 1 %). Slicing cuts and caps each closed surface on its own, so a cut through a cavity works. Hollow box: 1 solid, +0.00 %, whole and sliced; cylinder with a spherical cavity: -0.09 % whole, +0.01 % sliced, +0.03 % sliced through the cavity. Parts side by side are untouched; golden gate unchanged; tests `tests/test_voids.py`. Limit found: a dense noisy part with a sealed cavity (a stress case) mostly stays triangles and ran out of time and memory.
- **Fixed: the OpenSCAD converter filled the cavity of a polyhedron or imported mesh.** CSG cavities (`difference()`) were always exact, and nothing ever came out inside out; but a `polyhedron()` (or a mesh OpenSCAD renders, such as an imported TinkerCAD STL) with a sealed cavity came out as two solids, the cavity filled (+67 % on a hollow box), and specks left inside became overlapping solids. The closed surfaces are now read by the way they face in the file: facing in, a cavity (cut out); facing out, material (fused), except a sealed one bigger than 1 % of the part round it, which is a cavity with its faces the wrong way round (as a slicer and the mesh converter read it, so both converters give the same part); smaller ones are specks, absorbed. All 8 hand-written test models exact; tests `tests/test_scad_cavities.py`; CAVITIES_AND_CAD_SEAMS.md section 3.
- **Seam lines on CAD meshes too.** A coarse CAD cylinder's facet rows looked like seams (768 false edges on a 48-facet cylinder); a facet row runs between exactly flat facets, so an edge whose parallel neighbours are flat to 0.005 degrees is now a facet edge, not a seam. Then no false seams on cylinders of 24 to 360 facets, spheres, a box or the golden knob, and a real 0.08 mm parting ridge on a clean CAD tube is found; `seam_lines = auto` now looks on every mesh.
- **Fixed: a whole area left as triangles when its swept face failed** (found on the S99 grip, 24 November 2026). The lathe-first step had claimed the whole grip (1,149 mm², 4,690 triangles) as one extruded surface; that face came out invalid, and a failed swept face (lathe or extruded) went to triangles whole. It is now cut into ordinary freeform patches and fitted; patches that miss the limit become triangles as before. S99's tip piece: 4,797 → 2,118 faces, 319 → 169 s. Golden gate unchanged.
- **New: shallow seam lines kept as edges** (`seams.py`, setting `seam_lines`: auto = scans only, on, off). A moulding's parting line (S99's grip: two, on opposite sides, bent 4 to 20 degrees, below the sharp-edge angle) is found as a long thin band of edges that bend more than their parallel neighbours, a cut line is run along its crest to the nearest edge at each end, and the line is kept as an edge: patches stop at it, and the reduction cuts the mesh open along it so it keeps every point of it. S99's tip piece with it: 166 regions as triangles instead of 219, 510 NURBS faces instead of 393, worst deviation 0.158 mm instead of 0.217, for about 50 % more time on that piece. **The whole sliced S99: 278 s (451 s earlier the same night), 3,419 faces (5,024), one closed valid solid.** Write-up and pictures: FACET_CLEANUP.md section 5; tests `tests/test_seams.py`.
- **Fixed: half the fitted faces on a real scan were thrown away by an area rule that was wrong for small faces** (FACET_CLEANUP.md). The "geometry check" that turned 189 faces of the sliced S99's tip piece into triangles was, in 350 of 380 checks, an area test: a built face had to cover the mesh's area within 15 %. The rejected faces were tiny (median 0.68 mm², off by 17 to 42 %), and that is no error: a face's edges are fitted only to the tolerance, and on a 0.8 mm patch an edge 0.08 mm out moves the area by about 20 %. The area may now also differ by the face's perimeter times the tolerance (a gross mistake is still caught; test `tests/test_face_check.py`). S99 sliced into 2: **270 regions as triangles instead of 561, 670 NURBS faces instead of 384**, one closed valid solid, mean 0.021 mm from the mesh; golden gate unchanged.
- **Measured, not kept:** a patch over each clump of leftover triangles at the end (the author's idea). On S99's tip piece one plate per clump would cover 4 % of the triangles (10 of 25 small clumps within 0.3 mm); most triangles sit in a ring round the grip and one big clump, which one patch cannot take. Also measured: weighting the cut position by creases (the slow piece had four times the creases) moves the target but not the S99 cut (the thin neck stays the best seam), and 3 pieces instead of 2 took 843 s against 451 s and did not stitch. Both written up in FACET_CLEANUP.md; the weighting is off (`FEATURE_WEIGHT = 0`).
- **Fixed: turned parts of a scan came out as freeform "porridge" instead of clean lathe faces** (reported 23 November 2026 on S99, sliced). Two causes:
  1. **Each sliced piece chose its own route.** The whole part reads as *mixed* (lathe 56 %, lathe shapes fitted first); its pieces read as *organic* (lathe 40 % and 32 %), and the organic route fits no lathe or round shapes. The engine and the route are now read off the whole part once and every piece follows them (the axes stay each piece's own).
  2. **The lathe search fitted one axis to a whole smooth area** (also when converting whole: the author's whole S99 run found "0 lathe / round"). On S99 the fat grip, out of round by up to 0.19 mm, set that axis; the thin tip, round to 0.015 mm about its own axis, sat 0.1 to 0.14 mm off it, so 4 % of the tip end was claimed. When one axis claims less than half, the area is now **cut at its shoulders (where the radius jumps) and each section is fitted with its own axis**: 29 % of that piece claimed as 6 lathe faces (the grip, not round to the tolerance, stays freeform), and the tip end's piece went from all-facet or all-freeform to **67 % exact swept faces**, mean deviation 0.011 mm. Picture: `docs/research/images/s99-lathe-sections.jpg`. Test: a stepped shaft whose thin end is 0.15 mm off axis (one axis: under 20 % of the thin end; sections: over 90 % of both).
  Also fixed: three SVD calls in the lathe code built a full square matrix (2.28 TiB for one big lathe face in the test above); they now use the thin form.
- **Fixed: a piece kept running after its job was stopped.** The watch on the parent was a thread inside the piece, and no thread can run while OpenCASCADE is busy (it holds Python's interpreter lock for minutes). Found here: a piece ran on for half an hour after its job was killed. The watch is now a tiny process of its own (tested with a piece stuck in a call that holds the lock).
- **New: leftovers from an older version are dealt with** (`tostep/core/tidy.py`, `tools/tidy_install.py`). Copying a new release over the old folder keeps every file the old one had and the new one does not, and a leftover plug-in under `tostep/` would still be found and loaded. Each release now carries `RELEASE_FILES.txt`; at start-up the app moves leftovers under `tostep/` into `_old_files/<date>/` (never deletes; not in a git repository), and `python tools/tidy_install.py` lists the rest and moves them on a yes. `Files/`, `Output/`, `runtime/`, `settings.json`, logs and `.git` are never touched.

- **Faces the mesher would not draw are now drawn from their own surface.** The real S99 scan's STEP had three swept faces (a quarter of its surface) that OpenCASCADE's mesher left empty or mostly empty: the preview showed holes (the "missing" iron section and cylinder wall) and the deviation check, measuring against the holes, said 0.33 mm mean and 5.2 mm worst for a result that is 0.026 mm mean and 0.13 mm at the 99th percentile. A face drawn under 85 % of its exact area is now sampled over its parameter range, inside its wires, and triangulated; only then is a coarser retry of the mesher tried. Paper D31.
- Heartbeat lines no longer print a negative time ("-1:58 in this step") when the interpreter lock kept the ticker waiting for minutes; the log says when you answered "yes, a scan".

- **One folder for your files: `Files/`** (was `Output/`, with the upload hidden in `runtime/work`). A dropped STL is saved into its own project folder, `Files/<name>/`, and the STEP and the `.log.txt` land beside it (a chained job, or a file you put in a project folder yourself, uses that folder too). Dropping a file that is already there, byte for byte, reuses it (no second copy). The scratch folder now holds only temporary job files. `TOSTEP_OUTPUT` still overrides the folder.

- **Every job's whole log is saved** as `<result name>.log.txt` beside the STEP file (found missing when the real S99 run's console had only the last lines). Best effort: a read-only folder never fails a conversion.
Reported (19 November 2026): the real S99 scan converted in 15 minutes but as 6 flat faces, 5 round faces, 472 freeform patches and 610 facet regions (worst point 2.09 mm). Then: *"assuming everything is a scan and straightening already straight triangles could cause trouble: run the ghost and box benchmarks, apply what is useful, and perhaps ask with a dialog."* Research note: `docs/research/SCAN_EDGES.md`.
- **Why a scan came out as hundreds of patches:** noise tilts neighbouring small triangles by about 10°, 11 % of the edges looked sharper than the crease angle, and the patch layout cut the surface at each (1,514 freeform patches of about 15 triangles on the stand-in).
- **New: edge-keeping smoothing** (`edgesmooth.py`, bilateral normal filtering): triangles are averaged only with neighbours that already point nearly the same way, so edges stay. Stand-in scan: neighbouring triangles 9.8° → 1.1° apart, mean distance to the true shape 0.013 → 0.007 mm, 2.4 s. Points on real edges and corners are pinned (a clean box's corners had moved 2.4 tolerances; now 0.10). `TOSTEP_EDGESMOOTH=0` turns it off.
- **Changed: "is it a scan?" is a better test.** 0.11.3 asked how far three smoothing passes moved the points and called two clean organic meshes scans. Now: over 100,000 triangles and neighbouring triangles tilted 2° or more at random (13° on every scan stand-in, 0.00 to 0.09° on every clean mesh tried: box, cylinder, ghost, rounded box, organic), or the clean-up had to act.
- **New: the question.** Before a file over 4 MB is converted the page asks the server if it looks like a scan, and if so asks: *Yes, treat it as a scan* / *No, it's CAD: use Classic* / Cancel. *Advanced → Is it a 3D scan?* and `--scan-mode auto|scan|cad` set it for good. Clean CAD and small files are never asked.
- **Changed: only scans are reduced and smoothed.** The 0.11.3 plain pre-reduction ran on every dense mesh and turned a clean 786,000-triangle box from 6 faces (0.11.1) into 11. A scan whose route is lathe or prismatic gets the smoothing and a scan route (guesstimate on, no histogram crease, no second reduction); any other scan is converted as in 0.11.3 (a bent organic stand-in took 307 s on 0.11.3, over 18 minutes and no result with the smoothing; with this rule 339 s).
- **Fixed: a CAD crash from 0.11.2, found by the golden gate.** The scan clean-up threw away every piece under 20 triangles as a "speck", so a small multi-body CAD part (two boxes of 12 triangles) lost everything and failed with `IndexError`. A piece is a speck only if tiny in area, or a handful of triangles *and* under 2 % of the biggest; if nothing is kept the biggest stays.
- **Changed: the prepared mesh is kept for the second engine** (the Standard preset looks with Quad patches, then hands over to Ladder; both loaded and prepared the same file).
- **Measured on the soldering-iron stand-in (Standard, Moderate):** 0.11.3 23.5 min, 78,547 faces, every curved area facets; this build 6 to 16 min across variants, 7,099 to 28,082 faces, 5 % of the area as facets in the best. **One of four runs hung** for over 37 minutes in the first "which faces cannot be drawn" mesh of the whole shape (found with py-spy); 0.11.3 has the same call. Not fixed (next step in SCAN_EDGES.md section 7).
- **Not run on the real S99 file with this build.**
- Tests: `tests/test_scan_edges.py` (15), all 240 pass; golden gate clean.

## 0.11.3-wip — a closed scan is a scan too, a sign of life with the stage and the clock, power settings, fewer round trips to the graphics card
Reported (19 November 2026): the S99 scan, 620,944 triangles, was *still very slow* on Turbo: 40 % processor at first, then after 30 minutes 15 %, and the last log line 21 minutes old. This build's version number was still 0.11.1-wip although it already held the 18 November scan changes, so nothing on screen said which build was running: **from now on the version number changes with every build** (this one is 0.11.3-wip; the 18 November scan work below shipped under the old 0.11.1-wip label).
- **Why the scan changes did nothing for it:** they started only when the *scan clean-up* had to act (loose pieces, holes). The real scan is one closed piece, so the clean-up did nothing, and with it went the light denoise and the pre-reduction. The guesstimate reduction then worked on all 620,000 triangles (351 s on the author's laptop, in the screenshot), and the noise was fitted as it was.
- **Changed: a dense mesh is a scan.** Any mesh over 150,000 triangles gets 3 light Taubin passes (kept only if there is noise to remove: the median point moves 0.054 mm on the test scan, 0.0000 mm on a clean dense mesh, so a clean one is left exactly as it was) and a plain quadric reduction to 150,000 triangles (3.4 s; kept only if the surface moved by no more than half the tolerance, else tried at twice the count). A reduction that comes out with stray non-manifold edges is now repaired (cut, then holes closed) instead of being thrown away. *Scan clean-up: off* skips all of it. On the closed test scan (648,638 triangles, Quick, 2 cores) the guesstimate reduction took 17 s instead of 351 s on the full mesh, and patch layout finished at 98 s where before it was still going after 5 minutes.
- **New: a sign of life that says where it is.** Every step of a conversion is named. While the log is quiet the page's progress line now reads "now: building faces and sewing them into a solid (4:12 in this step) · CPU 3.9 of 4.1 GHz". The worker writes a small status file and the app's server reads it, because while OpenCASCADE is working (writing and reading back a STEP of 60,000 facets, sewing) it holds Python's interpreter lock and nothing inside the worker can print. A "still ..." line is also written to the log when it can, and at the end *Where the time went* lists the steps that took 5 % or more.
- **New: the power check.** At the start of a conversion the log says if the computer is on battery, in a power-saving mode, has turbo boost off or the processor capped. About a minute in, the page checks again with the processor busy and says if its clock is below 45 % of its top speed. Linux (cpufreq, intel_pstate, power-profiles-daemon), Windows (power plan) and macOS (Low Power Mode) are read; nothing is changed. Guide: [docs/guide/performance.md](docs/guide/performance.md#power-settings).
- **Found by measuring, and the reason for 15 % processor:** the long silent stretch is not fitting. On the closed test scan (Quick, 2 cores, 15.9 minutes in all) **68 % of the run, 10 min 46 s, was the write-and-read-back repair loop** after the faces are built: up to 6 rounds, each merging faces, writing the whole STEP (about 10,000 faces, 427 areas as facets), reading it back, meshing the whole shape and testing every round face, then making the 1 to 3 faces it found into facets. It is one OpenCascade thread, so on an 8-thread laptop one busy thread is 12 to 15 %, whatever profile is chosen: Turbo cannot help a step that cannot use more than one core.
- **Tried and reverted: a time cap on those rounds.** With the rounds limited to 15 % of the time budget the run stopped them at 6:45 as intended, then hung for over 6 minutes in the final deviation measurement, inside OpenCascade's mesher, on a face it cannot draw: the very kind of face the rounds exist to catch. A faster run that can hang or write a file other CAD programs cannot draw is worse than a slow one, so the rounds are unchanged; a comment in the code says why.
- **Not fixed:** each write-and-read-back round is as slow as before (the next step: find the faces that cannot be drawn with a cheaper test before the first full round, so fewer rounds are needed), and a scan still comes out partly as facets when noise defeats the fit (denoise inside face groups, paper D25). Both are in `docs/research/SLOW_SCAN_2.md`. Tests: `tests/test_power_and_dense.py` (17).

## Before 0.11.3-wip (not versioned at the time) — fewer round trips to the graphics card
Reported: on an M5 MacBook with the card on, the Halloween cat (Fine preset) ran about twice as fast, "not as fast as expected".
- **Why only 2x:** the card scores only the v2 fitter's shape guesses. The rest of a conversion (building faces, sewing, STEP writing, the first pass of Fine) is OpenCascade, which is processor-only, so the whole job cannot speed up by more than the share the scoring has. In Fine on an Extreme profile the first pass and v2 also run side by side, so the job takes as long as the slower of the two.
- **Changed (all graphics cards, Apple Metal, Nvidia CUDA alike):** each block of guesses used to upload the whole triangle sample again and wait for the card before the next block. The sample is now uploaded once per round, blocks are queued, and the answer is read back once (`accel.score_blocks(sync=False)` + `accel.gather`). Blocks are 1024 guesses instead of 256. Same maths: the 37 GPU tests pass and a whole v2 conversion (PyTorch on the processor) gives the same faces and deviation as NumPy.
- **Not measured on a real card.** The saving is in fixed costs (uploads, waiting), so it should help most on small rounds; the size of it on the M5 is unknown. Press *Test it* and convert the cat again, then send the two times.
- **Low-end machines: the Potato profile reduces big meshes first.** Meshes over 30,000 triangles are reduced (outlines, flat faces and round features kept; the log says so) before converting. Measured on a 2-core Linux machine, 82,000-triangle organic test mesh, Quick engine: 107 s whole, 86 s reduced to 40,000, 45 s reduced to 20,000, 60 s with the Potato profile's 30,000; all closed, valid and inside tolerance. The price: a smooth part can come out as more, smaller faces (25 faces whole, 252 at 20,000 on the same mesh). Only Potato does this; Moderate and Extreme convert at full size. Switch profile, or untick *Protect memory*, to turn it off. `tests/test_potato_ceiling.py`.
- **Paper:** `docs/research/SOLID_EVIDENCE.md` / `.pdf` is now version 1.2: 23 figures and screenshots (before: none), new disclosures D16 (graphics-card scoring) and D17 (triangle ceiling), and updated research list, field report, honesty ledger and citation. D1–D15 are unchanged from version 1.1. `tools/build_paper_pdf.py` now embeds pictures.
- **New, experimental, off by default: the Coons gap filler** (*Advanced → Gap filler*, `--gap-fill`). Where the normal fit misses a freeform patch, a four-sided Coons patch is built on the patch's own outline (grown outwards along the mesh, then trimmed back by the shared outline), with its inside fitted to the mesh as in the Quad patches engine. Choices: plate filler (default, unchanged), Coons then plate, Coons only, none. Measured on the coarse blob and the ridged knob, each filler tried on every hard patch: within the tolerance on 14 of 29 patches against 6 for the plate filler, but about twice as slow per patch; whole parts came out about the same (blob 21 faces instead of 26 at 0.145 against 0.141 mm; knob unchanged; on a 64,950-triangle cat-like figure it was used on 1 of 57 patches and added 165 s). Tests: `tests/test_coons_fill.py`. Paper D18.
- **Per-region hybrid (quad patches plus exact faces): measured, not built.** On a blob cut flat at the bottom, neither quad remesher keeps an open boundary (QuadriFlow's edge ended 3.9 to 8.1 mm off the cut), and QuadriFlow's sharp-edge option left 24 of 56 rim quads crossing the rim (0.379 mm off, not closed). The method and the repair that would make it work are written up as paper D19.
- **Paper version 1.3:** D18 and D19, Figure 3 (the claim ladder) redrawn with what is built today (the old drawing said "not yet" for four-sided patches and Coons fill, though the Quad patches engine already made them), two new figures, the honesty ledger updated.
- **Paper version 1.5** (18 November 2026): D20 scan clean-up and the 3-hours-to-8-minutes measurements, D21 the faster patch layout (now described in full), D22 the background preview, D23 the SolidCraft link, and two ideas not built: D24 two triangles for a flat, D25 denoising inside face groups. Four new figures (29 in all, renumbered in reading order); the running joke in section 0 retired.
- **3D scans: much faster, and a clean-up step** (18 November 2026). A 620,924-triangle scan of a soldering iron took 3 h 6 min on Draft. On a stand-in scan with the same problems (653,119 triangles, noise, holes, 973 fragments, a turntable plate) Draft now takes **7.7 min** (closed, valid, 65 flat and 390 round faces, worst gap 0.085 mm) and Quick **8.4 min** (closed, valid, 0.052 mm, but all facets). Changes: *Scan clean-up* (new; Advanced, `--scan-cleanup`; automatic when the mesh isn't one closed piece) removes loose pieces, cuts non-manifold edges and fills holes; a dense scan gets 3 light denoise passes and a plain quadric pre-reduction to 150,000 triangles; a plain reduction stands in when the feature-keeping one can't stay closed (before, the run silently fell back to every triangle); Quick reduces meshes over 60,000 triangles; patch layout is 6x faster per step with identical results and logs a heartbeat every 20 s; the safety checkpoint is skipped above 60,000 triangles and under a 10-minute budget; the result preview is built in the background when a job finishes. Scans still come out largely faceted; a feature-aware denoise is the next step. Tests: `tests/test_scan_cleanup.py`. Note: `docs/research/SCAN_CLEANUP.md`.
- **Intel graphics: looked into, measured, not added.** A UHD 620 laptop said Intel graphics "need a different PyTorch build (XPU)". That was misleading: PyTorch's Intel build supports only Arc and Core Ultra graphics, and Intel says older UHD / Iris graphics will not be supported. The message now says so. And it would barely help: profiling the v2 fitter (the only part a card speeds up) on five test meshes put shape scoring at 0.2–9 % of the run (64,950-triangle cat-like figure: 1.1 s of 666 s), so even a perfect card saves a few percent. This also contradicts the 0.11.2 reading of the M5's 2x (scoring at least half the run); the GPU guide and paper (v1.4 note under D16) are corrected. Note: `docs/research/INTEL_GPU.md`.
- **New, experimental: SolidCraft link** (10 November 2026). SolidCraft (open-source Fusion-style CAD) has no plug-in runtime yet, so the toolbox talks to a running SolidCraft through its documented local control channel (token-protected, this computer only): *or take the selected mesh body from SolidCraft* under the Mesh drop area, *Send to SolidCraft* on every STEP result, and `tostep solidcraft` (all selected bodies, `--body`, `--file`, `--status`). Uses only `selection.get`, `file.export_stl` and `file.insert_step`; the mesh body is left alone. Tests: `tests/test_solidcraft.py`, against a stand-in that follows SolidCraft's protocol docs. **Not yet run against a real SolidCraft.** Guide: `docs/guide/solidcraft.md`; research note: `docs/research/SOLIDCRAFT.md`.
- **README and guides: more pictures.** The front page now shows the quality presets as the app draws them, the same three parts converted the normal way (Classic) and with roughing first (Staged), and the ghost test model with Guesstimate; the user guides show them where those features are described. All are the paper's own figures.
- **Tried and dropped:** a fast area for triangular faces instead of OpenCascade's integral. Exact (3e-9) but no faster once timed outside the profiler.

## 0.11.1-wip — graphics cards: seen is not the same as usable; renamed Twoo STEP CAD Toolbox
- **Renamed** (author's pun on to / two / too): *To STEP CAD Toolbox* → **Twoo STEP CAD Toolbox**, repository `twoo-step-cad-toolbox`, start files renamed to match. The package `tostep`, `TOSTEP_*` variables and CAD ids keep their names on purpose (D14).
Reported: the M5 MacBook showed nothing for graphics acceleration; a Ryzen 5 laptop with built-in Radeon graphics and a GTX 1060 showed the Nvidia card but it could not be selected.
- **Why the M5 showed nothing:** the graphics settings were inside the *Performance* card, which is hidden unless the *Advanced* preset is chosen. There is now an always-visible **Graphics card** box on the Convert tab.
- **Why the GTX 1060 could not be selected:** the tick-box stayed greyed out until a GPU pack was installed, and that pack was plain `pip install torch`. PyPI's current PyTorch has no code for Pascal (GTX 10-series) cards, so even an installed pack saw the card and failed on every operation. Now Pascal / Maxwell / Volta cards get the CUDA 12.6 build (`torch>=2.6,<2.15`, the last line that has it), and a real test, not the word "available", decides whether a card is ready.
- **New:** every card is listed with a tag (Ready / Needs support installed / Installed support does not work / Not usable) and a sentence saying why; one button installs or reinstalls the right build; **Test it** times the card against the processor; **Look again** re-reads the cards. The tick-box is never greyed out.
- **New command:** `tostep gpu` (list), `tostep gpu --install`, `tostep gpu --test`.
- **Safer:** a card that is seen but fails its test is ignored and the conversion runs on the processor, so a card problem cannot fail a conversion. Before this the v2 scoring would have thrown and fallen back mid-job.
- **Found on the first real test (an M5 MacBook):** the box said *Ready*, then *Test it* failed with "Cannot convert a MPS Tensor to float64 dtype as the MPS framework doesn't support float64". Apple's graphics backend has no float64 at all, and the scoring asked the card for a float64 answer. This bug is as old as the GPU pack: on a Mac the card path always threw and quietly fell back to the processor, so no Mac ever used its GPU. Fixed (inputs are converted before moving to the card; the answer is brought back to the processor before widening). *Ready* now requires the real scoring (planes, cylinders and spheres) to run on the card, not just matrix multiplication, which is why the box wrongly said Ready. **Not yet re-tested on the M5** — press *Test it* again; if another operation is missing on Metal, the box will now name it.
- **Honest limits:** the GPU speeds up only the v2 fitter's shape scoring (the *Fine* preset and *Second pass*), nothing else. AMD and Intel graphics are not used (PyTorch has no build this installer can set up for them). The route for GTX 10-series ends when PyTorch 2.14 is no longer installable. Not tested on any real card; see [docs/guide/gpu.md](docs/guide/gpu.md).
- **Tests:** `tests/test_gpu.py` (simulated GTX 1060 + Radeon laptop, M5, silent driver, endpoints, page placement; with PyTorch installed, the real maths against NumPy and the seen-but-cannot-run guard).

## 0.11.0-wip …`), so keep that shape. Everything before 0.11.0 is the history of the project this one replaced:
[docs/history/CHANGELOG-stl2step-0.10.2.md](docs/history/CHANGELOG-stl2step-0.10.2.md), unedited (see [LEGACY.md](LEGACY.md)).

## 0.11.0-wip — a new name, a new shape, the same maths
First version of Twoo STEP CAD Toolbox, the long-term-support successor of STL2STEP / EVERYTHING to solid (last version 0.10.3-wip, now frozen).
- **One small core, tools as plug-ins.** Every tool (mesh → STEP, Jetwash, SCAD → STEP, Hardpoint STL, Image → STEP) is a folder with a `manifest.toml` and a `run(job)`; the web page, the command line and the CAD buttons are built from the manifests. Contract 1: [docs/PLUGIN_CONTRACT.md](docs/PLUGIN_CONTRACT.md). Adding a tool: [docs/ADDING_A_PLUGIN.md](docs/ADDING_A_PLUGIN.md).
- **Algorithms untouched.** Files were moved, imports rewritten mechanically. On the test knob the new layout writes a STEP with the same face count (69) and the same byte length (432,037) as 0.10.2.
- **One FreeCAD workbench and one Fusion add-in**, both thin: one shared bridge to the command line, one shared hardpoint reader, put together at install time. Renamed `TOSTEP`; new Fusion add-in id. Hand-written; **never run in the real programs** (LTS gate 4).
- **Golden benchmark** (`tools/golden.py`, `benchmarks/golden.json`): nine small generated parts with written limits; the release gate. It also locks in a known weakness: Classic leaves a 96-sided cylinder as 98 flat faces where Standard and Quick make 3.
- **Tests:** the 0.10.2 suite ported, plus 29 contract tests (manifests, registry, parameter rules, import layers, headers, page assembly, the CAD-command promise), 4 CAD-adapter tests and 3 headless-browser tests. Layers are enforced: plug-ins do not import front ends; a plug-in imports another only if it lists it in `requires`.
- **`pip install .`** works (console command `tostep`); the double-click start files remain the way for most people.
- **CI and release workflows written** (`.github/workflows`): tests + golden on Linux, macOS and Windows, versions recorded; release from `tostep/version.py`, newest four kept. **Not yet run on GitHub.**
- **Added:** `[io] preview` manifest flag (a plug-in whose result is not a mesh, so no 3D preview is offered); a clear error when a plug-in reports success without writing its result file; `TOSTEP_PLUGIN_PATH` for private plug-ins; a bad `--preset` is now a sentence, not a traceback.
- **Fixed on the way over:** Image → STEP's token-sheet error path crashed with a missing `import sys`.
- **Renamed:** environment variables `STL2STEP_*` → `TOSTEP_*`; CAD command ids `STL2STEP_*` → `TOSTEP_*`; start files; the `app/` folder is gone ([docs/MIGRATING_FROM_STL2STEP.md](docs/MIGRATING_FROM_STL2STEP.md)).
- **Removed:** the drop-in plug-in system (replaced by `TOSTEP_PLUGIN_PATH`, decision D4); the stand-alone apps.
- **Still true, said plainly:** nothing has run on a real Mac, Windows PC, FreeCAD or Fusion; dependencies are version ranges, not pins; Image → STEP is experimental; Quad patches were tried on five synthetic shapes. See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) and the gates in [LTS_POLICY.md](LTS_POLICY.md).
