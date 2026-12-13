# The toolbox in the browser (0.12.8)

*12 December 2026. Follows [DEPENDENCY_DIET.md](DEPENDENCY_DIET.md): with VTK and matplotlib gone the install is small enough to think about running it on a web page.*

## What it is

`docs/app/` is a static page (published at `.../twoo-step-cad-toolbox/app/` with the project page). It runs the real converter inside
the visitor's browser: Pyodide (Python as WebAssembly) in a Web Worker, OpenCascade from the OCP.wasm project, the toolbox's own code
unchanged. Nothing is uploaded; the server only hands out files.

## The warning window

Before any download the page asks: about 200 MB plus the libraries it depends on, about 1 GB of disk, kept once, removable. **Yes**
starts the download with a progress bar made of real bytes (every file's size is asked first, speed and time left are shown, a failed
file is retried three times, Stop keeps what has arrived and Resume carries on). **No** downloads nothing, is remembered, and offers the
desktop version or a change of mind. Chrome's quota is shown ("room for about 10 GB here") and a warning appears under 1.1 GB.

The files are put in the browser's Cache Storage under one name; a small service worker answers from there first. That is what makes
the second visit instant and offline-capable, and what "Remove downloaded data" deletes.

## What downloads

| Piece | From | Why |
|---|---|---|
| Pyodide 0.29.3 (runtime, standard library) | jsDelivr | Python in WebAssembly; the platform tag is `pyodide_2025_0`, Python 3.13 |
| numpy, scipy, shapely, networkx, lxml, opencv-python and what they need | jsDelivr (Pyodide's own builds) | the toolbox's libraries that Pyodide ships |
| `cadquery_ocp` 7.9.3.0 wasm wheel | yeicor.github.io/OCP.wasm | OpenCascade; the only piece nobody else builds for the browser |
| trimesh (pure Python wheel) | PyPI | mesh handling |
| `tostep.zip` (320 KB) | this site | the core and the mesh2step plug-in, `web_entry.py`, the rtree stand-in |

What is left out on purpose: the web server, the CAD front ends, the other plug-ins, matplotlib, VTK, psutil, pyfqmr, segno, mapbox-earcut.

## What had to change in the Python side

Run under a browser's rules (no threads, no processes, no psutil, no native rtree), the unchanged converter worked except for one
thing: **trimesh's nearest-point and ray searches need the `rtree` package**, which wraps a C++ library that does not exist in the
browser. `docs/app/shims/rtree/` answers the same question with a SciPy KD-tree over the box centres plus an exact overlap test. It
agrees with the real package on 3,000 nearest-point queries and 50 rays (0 differences) and on 60 random box queries in the test suite.
The converter's own fallbacks cover the other missing pieces (psutil: memory guess; pyfqmr and mapbox-earcut: those steps are skipped;
the heartbeat thread simply does not start). Tested on a normal Python with those modules blocked: a cylinder (slab route, 3 faces)
and a bumpy sphere (organic route, 1,212 faces) both give a closed, valid STEP with 0.003 to 0.07 % volume error.

## What was tested and what was not

Tested (headless Chromium, stand-in files): dialog wording, Yes / No, remembered No, a progress bar that never goes backwards and moves in
steps, the cache filled, a second visit downloading nothing, removal, no script errors. Tested (Python): the bundle alone converts.

**Not tested: the real engine in a browser.** The build machine cannot reach jsDelivr, the OCP.wasm site or PyPI's file host, so Pyodide,
the wheels and OpenCascade in WebAssembly have not been run. Things that may go wrong, in the order I would look:

1. `micropip.install` of the OCP.wasm wheel (platform tag, size, the 7.9 vs 8.x API). The desktop app is tested on OCP 8.x; the browser
   wheel is OpenCascade 7.9. Run the golden parts on a desktop with `cadquery-ocp-novtk==7.9.3.1` first.
2. Memory: a browser tab is limited (often 2 to 4 GB) and WebAssembly is 32-bit. Big scans will fail; the page warns above 60 MB.
3. Speed: one core, WebAssembly. Expect several times slower than the desktop app; the page shows a running seconds counter and the
   job's own log so it is never silent.
4. The 200 MB / 1 GB figures are the brief's estimate. The page measures the real total and shows it while downloading; put the real
   number in the warning once known.

## Where it fits

Not a replacement for the desktop app: a try-before-you-install page and a way to convert a small part on a computer you cannot install
things on (a locked-down work PC). The plug-in contract is unchanged; only mesh2step is packed for now.

## 0.13: every tool, its own page

*12 December 2026.* First report from a real run: on an i5 laptop with 8 GB, STL → STEP was at 20 % after 200 s, with the battery at
15 % and power saving on. Plugged in it went faster. So it works; it is slow; and battery saving makes it much slower (the pages now say so
when the computer is on battery).

**Layout.** `app/` is a hub with a tab bar; each tool is its own page (`app/stl2step/`, `app/jetwash/`, `app/cad2step/`,
`app/image2step/`, `app/scad2step/`), all sharing one download cache, one service worker and one engine script. Hardpoints is left out
(a proof of concept; desktop only). Each page has its own warning window that lists what that tool installs, with sizes measured from
the servers, and marks the parts another tool already downloaded. A tool whose parts are all here starts without asking.

**What each tool downloads** (checked by running each tool from the packed bundle with every other library blocked):

| Tool | Pyodide packages | Wheels |
|---|---|---|
| STL → STEP | NumPy, SciPy, Shapely, NetworkX, lxml | trimesh, OpenCascade (+ pyfqmr, mapbox-earcut if built) |
| Jetwash | NumPy, SciPy | trimesh, OpenCascade |
| CAD → STEP | NumPy, SciPy | trimesh, OpenCascade |
| Image → STEP | NumPy, SciPy, OpenCV | trimesh, OpenCascade |
| OpenSCAD → STEP | NumPy, SciPy | trimesh, OpenCascade |

OpenCascade is by far the largest part and is shared, so the second tool usually costs a few MB.

**OpenSCAD.** The plug-in needs the OpenSCAD program only to turn a .scad into a .csg; from a .csg it builds the solid itself. So the
browser page takes .csg files (OpenSCAD: File → Export → Export as CSG). Tested here with programs blocked.

**Speed, what was done and what it can't fix.**
- One core and WebAssembly: several times slower than the desktop on the same machine. Not fixable from here.
- Mesh reduction was missing (pyfqmr has no browser build), so Draft and Quick fitted the full mesh. The Publish workflow now builds
  pyfqmr (and mapbox-earcut) for Pyodide; untested until the next push.
- The browser starts on Draft (time budget 60 s for the fitting passes; reduction over 50,000 triangles when pyfqmr is there).
- The page shows where the time went (engine start, job, preview), so the next report says which part was slow.
- Each tool page starts its own engine (one page = one Python). Moving between tools costs a restart; the download is not repeated.

**The 3D preview** is the desktop viewer, moved into its own file, with touch added. The worker makes the preview data with
`tostep/core/preview3d.py`, as the desktop does.


## 0.13.1: one engine at a time

Seen on a real laptop: a conversion worked, then opening another tool page (and even STL → STEP again) ended in
`Failed to load dynamic library .../OCP.cpython-313-wasm32-emscripten.so ... InternalError: out of memory`.

Why: each page runs its own Pyodide in its own worker. With OpenCascade loaded that is about 1 GB of WebAssembly memory. A browser caps a tab's
WebAssembly memory, and the cap is shared pressure across tabs; the previous page's worker can still be alive while the next one starts
(a second tab, or the page kept for the back button). Loading OCP needs one large block, so it fails first.

What changed:
- the engine is stopped when the page is left (`pagehide`);
- a Web Lock (`twoo-engine`) allows one engine per browser; a second page retries for about 6 s (the old page is usually still closing), then tells the person to close the other tab;
- OpenCascade is installed before NumPy, SciPy, Shapely and the rest, so it gets the big free block;
- "out of memory" is shown with advice instead of a stack trace.

Not verified here: the real memory numbers (no real Pyodide/OCP.wasm in this sandbox). If it still fails with only one Twoo tab open, the next step is to
try the 4 GB memory limit flag in Pyodide or to drop SciPy for tools that do not need it.
