<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Twoo STEP CAD Toolbox: to-do (from 29 November 2026)

Source: [docs/research/LESSONS_FROM_UNSLICE.md](docs/research/LESSONS_FROM_UNSLICE.md) (measured on synthetic meshes only, 2-core cloud machine).
Batches A to C were built in 0.11.5-wip (29 November 2026; see the CHANGELOG and the notes linked per item).
Order = agreed build order. "Cheap" = light for the user's computer, or little code.

## Batch A: small, low risk (one release)

- [x] **A1. Log line before every silent native step** (pyfqmr, sewing, unify): "silent until it ends, about N s",
      estimate from triangle count. *Where:* every pyfqmr call, `splitrun` sew/fuse, unify. *Check:* a 3 M-triangle
      reduction shows the line before its ~55 s silence.
      *Done:* `meshnp.silent`; rates measured (pyfqmr ~400k triangles/s, so 3 M is ~8 s here, not 55); fuse rate a guess. BATCH_A.md.
- [x] **A2. Reduction that stays closed.** After pyfqmr: no `process=True` merge; drop both copies of doubled faces;
      join vertices only where float32 makes them one spot; closed check in NumPy. Port Unslice `rebuild.py` (~40 lines).
      *Where:* `classic.reduce_within` (Guesstimate, has no repair today: the real gain), `classic.plain_reduce`, `v2`.
      *First:* read the toolbox code to confirm `reduce_within` stops at the first reduction that opens.
      *Check:* the note's 6 noisy reductions stay closed (6/6, against 3/6 now); S99 run time and faces before/after.
      *Done:* 6/6 closed (3/6 before); Guesstimate T-part 252,996 → 15,810 (was not reduced). **S99 not run** (not available here).
- [x] **A3. "Closed" means closed after an STL round trip** (float32 positions joined). *Where:* hardpoint STL,
      `--save-labelled`, any STL writer. *Check:* Unslice's T-part case (3,720 pieces on read-back before the fix).
      *Done:* `meshnp.stl_closed`; hardpoint log, sliced pieces checked; test with a 1e-10 twin vertex.
- [x] **A4. NumPy closed check, volume and binary STL writer** instead of building a second `trimesh.Trimesh` of a
      huge mesh. *Where:* scan path first (Potato profile). *Check:* peak memory on S99 and a 3 M-triangle mesh.
      *Done:* 1.3 M scan load 1,957 → 1,320 MB; 2.6 M preparation 4,053 → 2,972 MB (low-memory 2,618). S99 not measured.

## Batch B: the slab route (its own release)

- [x] **B1. New rung before patch fitting** (Ladder / Standard): pick the axis (Z, then the others, or the most
      horizontal-face area); sections half-way between consecutive distinct vertex heights; group identical
      neighbours; extrude (holes as inner loops); fuse; unify; accept only inside the usual deviation check,
      otherwise fall through. Port Unslice `slabs.py` + `slabstep.py` (~400 lines), input from `mesh.section`.
      *Expected:* block with hole 87 → 7 faces, bracket 95 → 15 (synthetic).
      *Needs:* real CAD-exported STLs to test (ask Matthew), golden cases. Never fires on scans (no exactly flat levels).
      *Not tried:* tilted axes, several axes, nearly-flat levels.
      *Done:* `slabs.py`, first in the Ladder engine. Block with hole 58 → 7, cylinder 130 → 3 (synthetic CAD-style).
      Also fixed: holes in profile faces were wound like outlines. SLAB_ROUTE.md. **Still needs real CAD STLs from Matthew.**

## Batch C: after B

- [x] **C1. Cylinder witness from sections** (`profile2d._round_fit` on section loops) in Classic's primitive
      search. *Check:* the 64-segment through-hole that Classic wrote as 35 NURBS faces.
      *Done:* `witness.py`; block with hole 58 → 7, golden cylinder 98 → 3, knob unchanged. A wall that blends into a
      round is skipped (it broke the knob: 69 → 1,021 faces). CYLINDER_WITNESS.md.
- [x] **C2. Loft section picker by Douglas-Peucker** on (√area, centre x, centre y), tolerance 0.02 mm, cap 24
      sections, in `profile2d.pick_heights`. *Test first* on the knob, vase and filleted block (only a cone so far).
      *Done, as an option (off by default):* knob mean distance 0.166 → 0.048 mm but 9 → 25 faces; cone 5 → 2 sections.
      LOFT_PICKER.md.

## Later / ideas
- [x] (0.11.7) Fix the cone: experimental in 0.11.8 (cone_mode). Make it the default once tried on real CAD STLs. Then tighten golden `cone-observe`.
- [ ] (0.11.7) Volume check around each sewing pass (says which pass went wrong); run the volume guard in Quad patches and v2.
- [ ] (0.11.7) Find a real file where strict outlines changes the result (embossed text from Unslice's test print).
- [ ] (Unslice idea) Swept-region detection: a run of sections that is one outline rotated about an axis becomes one revolve.
- [ ] (0.11.6) Find out why Unslice's own launcher gave no tab on Matthew's laptop (a toolbox already running?).
- [ ] (0.11.6) Unslice README: point to the toolbox's Install tab installer instead of "the Install tab lists plug-ins".
- [ ] (0.11.6) Try the add-on installer on Windows and macOS (folder swap while files are open on Windows).

- [ ] Join a witnessed cylinder to a tangent round (C1 skips those walls today: the knob).
- [ ] Loft ends at the true ends instead of 1 % inside (sets the max distance on every loft).
- [ ] Run batch A on S99 and on a real 7th-gen i3; real exported CAD STLs for the slab route and the witness.

- [ ] Detect grid-like (marching cubes / voxel) meshes and remesh or reduce before fitting.
- [ ] Hardpoint STL written by Unslice so the fitter gets known faces (Unslice `docs/RESEARCH.md` §10).

## Carried over from earlier work (still open)

- [ ] Clean vents for round walls: cylinders and round-ended slots, same safeguards (sharp-bounded, ≤3× tol, logged).
- [ ] Gentle denoise on ragged rims before fitting.
- [ ] Cut sliced jobs by expected work, not length; more pieces than cores so a free core takes the next one.
- [ ] Loft integration (cut at stretch end planes, convert the rest, sew the loft in).
- [ ] Memory-aware slicing.

## Done in this tidy-up (29 November 2026)

- [x] **Fixed: the 0.11.4-wip zip of 25 November left `texture.py` off RELEASE_FILES.txt**, so at start-up the
      leftover clean-up would have moved it into `_old_files/` (the texture option would then fail when switched on).
      List rewritten; new test `tests/test_release_list.py` fails if a file in the release is missing from the list.

## Rules for every item

Log everything (CHANGELOG + research note), test + golden gate, update `SOLID_EVIDENCE` PDF, one release zip,
must finish on a 7th-gen i3 with a heartbeat, options that change geometry are opt-in and logged.
## CAD to STEP follow-ups (0.12.0)

- [ ] Try real IGES/BREP from SolidWorks, CATIA, Rhino and FreeCAD exports (trimmed surfaces, tolerances); tune the sew tolerance default.
- [ ] Carry colours and assembly names (XDE reader/writer). [ ] Let the Jetwash and Convert tabs accept IGES by routing through cad2step.

## Next, ranked (1 December 2026: docs/research/OUTSTANDING_FIXES.md, BLINDSPOTS.md)

0. [~] **0.11.9 built (EXPERIMENTAL_SET.md):** threads (opt-in, exact facets), tilted cones, turned-part route, Classic arc/witness fixes,
       volume warn in Quad/v2, 5 x note. Still open: lathe profile cut-points, a true helical thread surface, the housing's last facet region,
       whether Classic stays the manifest default.
   (Original blindspot list, kept for reference:) **Blindspots (BLINDSPOTS.md):** (a) a threaded rod takes 45-80 s and ends as 640 facet regions, 5.2 x tol: detect a
       screw motion, warn, skip the futile fitting or add a helical-sweep rung; (b) Classic (the default) keeps 6 faces of a
       shelled housing as facets where Staged gives a clean 28 faces: find why "6 faces failed the geometry check";
       (c) tilted-axis cones are 5 NURBS; (d) the worst-point warning now has a third real catch (the thread).

1. [x] **Cone recognition** — built as EXPERIMENTAL in 0.11.8 (`cones.py`, asked about on the page; CONE_RECOGNITION.md).
       Still open: tilted axes, partial rings (slot ends), an exact Geom_ConicalSurface for a cone that runs to its tip.
       Original note: cone witness (sections: same centre, radius linear in height) handed to the roughing builder.
       Frustums, chamfers, countersinks first; a cone to its tip second. Today: countersink plate 103 faces, chamfers come
       out as spheres, frustum 98 faces, cone 1.93 % light. Golden cases from `tools/cad_features.py`. Replaces the
       "Fix the cone" and "Build a cone primitive" items.
2. [x] Volume guard in Quad patches and v2 (both already compute the STEP volume; ~20 lines).
3. [x] Warn when the worst point is over 5 x the tolerance (13 parts, no false alarm; catches the cone and the Staged knob).
4. [ ] Lathe profile fitted to corners plus cut-line points (3 lines; coarse meshes give under 6 profile points today).
5. [ ] Decide: Classic is the manifest default but makes a torus 56 NURBS in 29 s (Ladder: 9 exact faces, 6 s).

## Choosing bodies, all tools (0.12.4)

- [x] Bodies card on Convert, CAD and Jetwash; `--list-bodies` / `--skip-body` (`docs/research/BODIES_ALL_TOOLS.md`).
- [ ] Try it on a real multi-part scan and a real STEP assembly (over 400 bodies today says "convert it whole").
- [ ] Let a mesh body be split by a size cut (drop every speck under N triangles in one click) for scans.
- [ ] Add the card to the Hardpoints tab if labelled STLs with several bodies turn up.

## OpenSCAD converter follow-ups (0.12.3)

- [x] STL output (STEP / STL / both, three qualities) and leaving bodies out by tick box (`docs/research/OPENSCAD_STL_BODIES.md`).
- [ ] Try it on a real OpenSCAD model with a slicer: open the STL, check it is closed and the holes are round.
- [ ] Click a body in the Preview 3D window (not only the small pictures) to untick it.
- [ ] Name bodies by the module they came from (OpenSCAD's CSG export drops module names; needs a marker comment convention).
- [ ] Split touching parts into separate bodies (today parts that touch are one body).

## From the Unslice bug report (0.12.5)

- [ ] Decide whether the time budget should count face building and sewing (issue 5; changes what saved budgets mean).
- [ ] Re-measure sewing past 20,000 faces on a real slow laptop and replace the cubic guess (issue 6).
- [ ] Unslice can drop its own kind-list workaround and use `[web] joins` / `[bodies]`.

## Golf ball (0.12.6)

- [ ] Find why a sphere face closing around the pole is written so it reads back as the complement (fix the writer instead of demoting to facets, so the lip stays an exact sphere).
- [ ] Make the final volume check act: with the volume guard on "warn", a +2,400 % volume still ships the STEP; consider "fallback" as the default when the volume is off by more than 5 %.
- [ ] Keep the tape dispenser STL as a slow regression sample (100 s) outside the normal suite.

## In the browser (0.12.8)

- [ ] **First real run** of docs/app on github.io (Chrome): does `micropip.install` accept the OCP.wasm wheel, does `import OCP` work, does a cylinder convert? Send the page's log if not (the red text under the bar).
- [ ] OCP.wasm is OpenCascade 7.9; the desktop app is tested on `cadquery-ocp` 8.x. Run the golden parts with 7.9 on a desktop first (`pip install "cadquery-ocp-novtk==7.9.3.1"`) to find any API difference before blaming the browser.
- [ ] Real download size: the page shows the measured total; put the number it shows into the warning text (now "about 200 MB").
- [ ] A shared home for the wheels (the OCP.wasm site is someone else's): copy the wheel into a GitHub release of this repo once it works.
- [ ] Threads: Pyodide has none, so the engines run one core. Consider an optional `crossOriginIsolated` build later.
- [x] Add the 3D preview (the desktop page's viewer) to the browser page (0.13.0).
- [ ] Check the Publish run's "Browser builds of the optional speed-ups" step: did pyfqmr build for Pyodide 0.29? (the page says "Speed-ups loaded: pyfqmr" when it did).
- [ ] Time Draft on a real part with and without pyfqmr, plugged in; put the numbers in IN_THE_BROWSER.md.
- [ ] OpenSCAD in the browser: openscad-wasm would let a .scad be dropped directly (a separate, bigger download).
- [ ] Pages themselves are not kept offline (only the downloads are); add the page files to the cache if offline use matters.

- [ ] Browser: confirm on a real laptop that moving between tool pages no longer runs out of memory (0.13.1); if not, try Pyodide's larger memory option or skip SciPy where unused.
