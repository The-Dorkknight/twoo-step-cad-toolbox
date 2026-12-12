<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Dependency diet: Twoo STEP CAD Toolbox + Unslice

Research note, 2026-12-09. Audited Twoo STEP 0.12.6-wip (commit 4fa0b68) and Unslice 0.3.4-wip (commit 4d3fe7d).
Sizes are Linux x86-64, Python 3.12/3.13 wheels; Windows/macOS sizes differ but the proportions hold.

## 1. What the apps actually use (from a scan of every `import` in both repos)

| Library | Installed size | What we really use | Verdict |
|---|---|---|---|
| **VTK** 9.6.2 (pulled in by cadquery-ocp) | **638 MB** | Nothing. Not imported anywhere. OCP links to it, so it has to be there today. | **Remove** (switch to `cadquery-ocp-novtk`) |
| **cadquery-ocp** 8.0.1 | 439 MB | 56 OCP modules, ~160 classes (STEP/IGES/STL I/O, BRep build/fix/booleans, BSplines, offsets, meshing, XCAF colours in Unslice) | Swap for novtk (380 MB); later, a custom trimmed build |
| **matplotlib** + pillow, fonttools, kiwisolver, contourpy… (pulled in by VTK) | 84 MB | One call: `matplotlib.path.Path(...).contains_points` in `classic.py` and `v2.py` | **Remove**, replace with 15 lines of NumPy (`pip_even_odd.py`) |
| **opencv-python-headless** | 173 MB | Twoo: imgproc, imgcodecs, calib3d (`findHomography`), objdetect (ArUco, QR). Unslice: **one** `findContours` call | Custom build ≈ 30 MB (estimate); Unslice can drop it entirely |
| **SciPy** | 111 MB | interpolate (splines), sparse + csgraph + linalg, spatial (`cKDTree`, `ConvexHull`), ndimage | Keep. Optionally delete its `tests` folders (19 MB) after install |
| NumPy | 54 MB | everywhere | Keep |
| lxml | 12 MB | trimesh's .3mf reader (toolbox has its own fallback) | Keep (small) |
| networkx, rtree | 11 MB | used inside trimesh (`closest_point` needs rtree) | Keep |
| shapely, trimesh, pyfqmr, earcut, psutil, segno, instant-meshes | ~20 MB together | as listed in THIRD_PARTY.md | Keep |
| scikit-image, PIL, matplotlib.pyplot, playwright, pypdf | — | only in `docs/research`, `tools/`, `tests/` | Not needed by users; fine as dev-only |
| PyTorch | GBs | optional GPU pack, only on request | Already optional; leave as is |

**Total today ≈ 1.54 GB installed** (≈ 345 MB of downloads), before Python itself.

## 2. Latent bug found on the way

`matplotlib` is **not** in `requirements.txt`. It only arrives because VTK depends on it. So the Classic engine's fast
face sampler (`classic._sampled_face_mesh`) and the v2 UV grid test silently rely on a dependency of a dependency.
If VTK goes, or VTK ever drops matplotlib, those paths fail. Proven: with VTK removed,
`tests/test_scan_edges.py::SampledFaceMesh` fails; with the NumPy replacement it passes.

`pip_even_odd.contains_points(poly, pts)` is a drop-in: same even-odd rule as matplotlib, chunked so memory stays
bounded on a potato PC. Checked against matplotlib on 300 polygons (a third of them deliberately self-intersecting
junk) and 1.5 million points: **0 disagreements**.

## 3. Tier 1: no building needed (do this first)

1. `requirements.txt` / `pyproject.toml`: replace `cadquery-ocp>=8.0,<9` with `cadquery-ocp-novtk>=8.0,<9`.
2. Add `pip_even_odd.py` (e.g. `tostep/core/pip_even_odd.py`) and replace both `from matplotlib.path import Path` uses.
3. THIRD_PARTY.md: change the OCP row to the novtk wheel; remove nothing else.

Tested on a clean install with no VTK and no matplotlib:

- **Unslice: 73 passed, 4 skipped** (skips are browser tests).
- **Twoo STEP: 405 passed, 14 skipped, 3 failed.** One failure is the matplotlib bug above (passes with the shim).
  The other two are test-only: the thread tests build their fixture with a trimesh boolean, which needs
  `manifold3d` (not installed by either environment; the app itself never uses trimesh booleans). Add `manifold3d`
  to a dev/test requirements file or build that fixture another way.
- All 163 OCP names both apps import resolve in novtk (the 10 "missing" ones are OCP 7 fallbacks behind `try/except`).
- Box → STEP write → STEP read → STL round trip works.

**Result: ≈ 1.54 GB → ≈ 0.76 GB installed (about half), ≈ 345 MB → ≈ 186 MB download.**

## 4. Tier 2: one custom wheel (OpenCV)

The stock headless wheel carries FFmpeg codecs, its own OpenBLAS + gfortran (≈ 47 MB, duplicating SciPy's) and modules
we never call (dnn, video, ml…). opencv-python's own build repo accepts `CMAKE_ARGS`, so a fork can build:

```
CMAKE_ARGS="-DBUILD_LIST=core,imgproc,imgcodecs,calib3d,objdetect,python3 -DWITH_FFMPEG=OFF -DWITH_LAPACK=OFF
            -DWITH_OPENCL=OFF -DWITH_IPP=OFF -DBUILD_TESTS=OFF -DBUILD_PERF_TESTS=OFF"
```

Estimated ≈ 25–40 MB installed instead of 173 MB (not yet built, so treat this as an estimate).
Their CI already builds Windows/macOS/Linux wheels; a few-minute job per platform.

**Unslice on its own:** it calls OpenCV once (`cv2.findContours` on a binary mask in `cnc.py`). A NumPy edge-tracing +
`shapely.polygonize` replacement (~30 lines) would let standalone Unslice ship **without OpenCV at all**, and lighten the
github.io (Pyodide) build too, which currently loads `opencv-python` just for that.

## 5. Tier 3: a trimmed OCP (biggest effort, biggest remaining win)

The OCP bindings are one monolithic 150 MB module, so you can't just delete unused parts: it has to be regenerated with
pywrap from a module list. Even novtk still ships ≈ 120 MB of viewer/image libraries (FreeImage, OpenEXR, TKOpenGl,
TKV3d, TKService, glTF/OBJ/PLY/VRML readers) that neither app touches. A build that wraps only our ~56 modules and links
only the needed toolkits (keep STEP, IGES, STL, XCAF) could plausibly land around 100–150 MB (estimate).
CadQuery's ocp-build-system shows the recipe; its notes say individual steps take 0.5–1.5 h, so this is
a GitHub Actions job with caching, per platform. Licences allow it: OCP and pywrap are Apache-2.0, OCCT is LGPL-2.1 with
an exception, which is satisfied by publishing the build recipe and sources, which a public build repo does.

## 6. "Fork and share with each repo": how to share it

Don't commit wheels into each app repo: GitHub refuses files over 100 MB, every clone would carry them forever, and it
breaks the small-release rule. Instead:

- **One shared repo** (e.g. `twoo-runtime`) holding only the build recipes (GitHub Actions) and THIRD_PARTY licences.
- Its **GitHub Releases** host the slim wheels (release files can be up to 2 GB each, and don't bloat clones).
- Each app's launcher installs from there first: `uv pip install --find-links <release URL> ...`, falling back to PyPI.
- One place to bump OCP/OpenCV for Twoo STEP, Unslice standalone, and any future sibling (SCAD2STEP, hardpoint STL).
- Tier 1 needs none of this: it's just a requirements change, because novtk is already on PyPI.

## 7. Newer, more compact libraries (checked 2026-12-09)

Installed sizes measured from the Linux x86-64 wheels.

| Replaces | Candidate | Installed | Verdict |
|---|---|---|---|
| OCP (380–1,077 MB) for **Unslice standalone** | **Arris 0.14** (pure Rust B-Rep kernel, Python wheel, MIT/Apache-2.0) | **14 MB** | **Worth a backend.** Tested on an Unslice-style job: 30 extruded 0.2 mm layers (120-point outlines) fused, then a hole cut, then STEP AP214. Read back in OpenCASCADE it matched OCP exactly: valid, 1 solid, 3,893 faces, 7,337.6 mm³. Smooth 7-section loft also valid. About 2× slower than OCP (10.2 s vs 5.1 s), and its STEP file was smaller (12.4 vs 15.0 MB). Gaps: no STEP colours (Unslice only needs them in `threadmark.py`), pre-1.0 so pin the exact version. |
| OCP for **Twoo STEP** | Arris | 14 MB | **No.** Twoo needs plate/Coons filling (`BRepFill_Filling`, `GeomFill`), sewing loose faces, `ShapeFix`, B-spline surfaces fitted to points, offsets of NURBS faces. Arris doesn't do these (and says it doesn't aim for OpenCASCADE parity). |
| OCP | occt-wasm (OCCT 8 as WebAssembly, ~4.7 MB compressed / ~21 MB loaded) | — | **Watch only.** Full OCCT incl. healing and XCAF colours, but only Rust and JavaScript interfaces, no Python. Good candidate for a browser build later. |
| OpenCV QR reading | **zxing-cpp** | 2 MB | Possible swap for the diagnostic-code reader (`QRCodeDetector`). Doesn't cover ArUco. |
| OpenCV ArUco | pupil-apriltags | 14 MB | Would change the calibration-sheet marker format; not worth it. |
| OpenCV image ops in Twoo | scikit-image | 30 MB (needs SciPy, already there) | ~70 OpenCV calls to port; the slim custom OpenCV build is the better route. |
| OpenCV in Unslice (`findContours`) | scikit-image `find_contours` | 30 MB | Own ~30-line NumPy + shapely tracer is lighter. |
| SciPy `cKDTree` | pykdtree | 2 MB | No gain: SciPy is still needed for sparse solvers and splines. |
| pyfqmr | fast-simplification | 1 MB | Same size class; no reason to switch. |
| (missing) trimesh booleans in tests | **manifold3d** | 4 MB | Add to test requirements: fixes the two failing thread tests. |

**What that means for Unslice on its own:** with an Arris backend (OCP kept as the plug-in path inside Twoo, and for coloured thread marks), plus the NumPy contour tracer instead of OpenCV, a standalone Unslice would need roughly NumPy + SciPy + shapely + trimesh + pyfqmr + psutil + Arris ≈ **200 MB installed**, against ≈ 1.5 GB today.

## 8. occt-wasm driven from Python (tested 2026-12-09)

**Can Python load it?** Yes. occt-wasm 3.3.0 ships one 23 MB WebAssembly file (4.7 MB brotli) with a flat C interface:
269 `occt_*` functions and only 18 imports (WASI basics plus 10 Emscripten leftovers that can be stubbed). The
`wasmtime` Python package (9 MB wheel, 29 MB installed) runs it. `owasm.py` is a ~60-line proof of concept.

**Speed:** the same 30-layer job (build 30 extruded outlines, fuse all, cut a hole) took **5.55 s in WebAssembly vs 5.1 s
in native OCP**, with an identical, valid result (volume 7,337.6 mm³). So WebAssembly costs very little speed for booleans.

**Problems found:**

1. **STEP/STL/BREP export fails in this build.** It writes through `/tmp/export.step`, but the module imports no
   file-open function, so outside the JavaScript version every file write fails ("exportStep: write failed"). Their own
   STEP round-trip test silently skips itself when the kernel doesn't load. Fix needs **our own Emscripten build** that
   writes STEP to memory (OCCT's writers can write to a stream) or links a WASI filesystem.
2. **Start-up:** compiling the 23 MB module takes ~22–27 s on this 2-core server (longer on a 7th-gen i3). wasmtime can
   cache the compiled code, after which loading takes 0.01 s, but **the cache is ~100 MB** on disk. The fastest-compile
   setting didn't help (21.7 s, 102 MB). First launch needs a progress heartbeat.
3. **API shape:** it's ~270 task-level operations (make_face, extrude, loft, fuse_all, sew, fix_shape, xcaf_set_color…),
   not OCCT's classes. A Python layer that *mimics OCP* is cheap only where our code maps onto those operations.
   - **Unslice (~41 OCP names): mostly covered** (wire/face/prism/loft/booleans/checks/healing/curve interpolation/XCAF
     colours), apart from export (problem 1).
   - **Twoo STEP (~152 names): not covered.** No surface filling (`BRepFill_Filling`, `GeomFill`), no 2D parameter-space
     curves (`BRepAdaptor_Curve2d`, used by the Classic sampler), no free-boundary analysis, no IGES, no fine-grained
     curve/surface evaluators (`GCPnts`, `Geom_*` constructors). Adding them means writing C++ glue and rebuilding the wasm,
     and Twoo's hot loops make thousands of small calls, which are slower across the WebAssembly boundary.
4. **Memory:** 32-bit WebAssembly caps the kernel at 4 GB, a real limit for big organic meshes in Twoo.

**Savings (installed, Linux x86-64):**

| Setup | OCP part on disk | Download | vs today (OCP + VTK + matplotlib ≈ 1,160 MB) |
|---|---|---|---|
| cadquery-ocp-novtk (Tier 1) | 380 MB | 64 MB per platform | −780 MB |
| occt-wasm + wasmtime, with compile cache | ≈ 152 MB (29 + 23 + 100 cache) | ≈ 14 MB, **one wasm file for every OS** | −1,010 MB |
| occt-wasm + wasmtime, no cache (slow start every launch) | ≈ 52 MB | ≈ 14 MB | −1,110 MB |
| Arris (Unslice only) | 14 MB | 4.5 MB | −1,150 MB |

Versus Tier 1, occt-wasm saves a further ≈ 230 MB installed and ≈ 50 MB download per platform, and only one binary to maintain.

## 9. Browser builds

OCP can't run in Pyodide. For STEP in the browser, OpenCascade.js supports custom builds exposing only chosen
classes; its own site runs on a custom build of 7.1 MB (2.4 MB compressed). That is the route for a github.io Unslice
that exports STEP, using the class list in section 1 as the starting point.

## 10. Update 2026-12-11 (done in 0.12.7-wip of Twoo STEP CAD Toolbox and 0.3.5-wip of Unslice)

- Tier 1 is applied: `cadquery-ocp-novtk` plus the NumPy point-in-outline module. See CHANGELOG and docs/DECISIONS.md D15.
- Correction to section 7: standalone Unslice has no CAD engine of its own. Its STEP output uses the Twoo code (`tostep`, OCP based), found via `UNSLICE_TWOO` / `toolbox-path.txt`. So Unslice gets smaller by sharing Twoo's smaller install, and an Arris port is **not** recommended now.
- `pip_even_odd.py` matches matplotlib's rule exactly (including points on an outline): 2.6 M grid points compared, 0 differences. Timing, matplotlib vs new: 100x100 grid / 1,500 edges 24.9 ms vs 1.1 ms; 700x700 / 7,448 vertices 6,064 ms vs 39.9 ms.
- Baseline of the old install: 406 passed, 14 skipped, 2 failed (the two thread tests, which need `manifold3d`).
