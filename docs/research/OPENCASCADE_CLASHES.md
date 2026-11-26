# Where our app and OpenCASCADE clash (24 November 2026, evening)

*Twoo STEP CAD Toolbox 0.11.4. The author: "please also check / anticipate for other clashes between our app and
OpenCASCADE; we've had a few." This is the list: what has gone wrong before, what was probed today, and what now guards each.*

## 1. The rules OpenCASCADE plays by (the ones that bite us)
1. **It cannot be interrupted from Python.** Its calls hold Python's interpreter lock for as long as they run, so no thread
   in the same process can fire a timer, print a heartbeat on time, or notice a cancel. Only another *process* can.
2. **It is mostly single-threaded.** STEP reading and writing, sewing, shape repair and unifying run on one core; only the
   mesher, the geometry check and Booleans can use several. (Containers would not help: each piece is already a process of its own.)
3. **Its tolerances only grow.** Sewing and repair raise an edge's tolerance to close a gap and never lower it again; the
   value is written into the STEP file and read back as part of the shape.
4. **Its mesher refines until a face is drawn to the deflection asked for**, however long that takes, unless told a smallest size.
5. **The Python binding (OCP) differs between versions** and does not expose everything (e.g. the list of reasons a face
   failed the geometry check cannot be read at all).
6. **Booleans and repairs can report success and hand back a bad shape.**

## 2. Incidents so far, and what guards each
| # | what happened | cause (rule) | guard now |
|---|---|---|---|
| 1 | the vase: meshing a shape a second time took over 5 minutes (0.9 s the first time) | 4 | meshes a copy, `BRepTools.Clean` first (0.11.3); smallest element (below) |
| 2 | a capped repair loop then hung over 6 minutes in the final deviation measurement | 4 | repair loop left uncapped (0.11.3); smallest element |
| 3 | pieces ran on for half an hour after their job was killed | 1 | the watch on the parent is a separate tiny process (0.11.4) |
| 4 | heartbeat printed "-1:58 in this step": the thread waited minutes for the interpreter lock | 1 | stage and clock read together (0.11.4) |
| 5 | a sliced S99 sat 30+ minutes at 88 % on one core: **one 15 mm² lathe face, 172 short trimming edges, endless refining** | 4 | **`classic.mesh_shape`: smallest element 2x the deflection (that face 0.2 s, measured deviation unchanged), several cores** |
| 6 | no way to stop a step that never ends: the time ceiling cannot fire inside OpenCASCADE | 1 | **new `core/hardstep.py`: the app (and a sliced job, for its pieces) reads the heartbeat from outside; a check step over 8 min or any step over 30 min is killed and the part is converted again as an exact faceted solid** |
| 7 | binding differences: `Bnd_Box.Get`, `TopoDS.Vertex_s` vs `TopoDS.Vertex` | 5 | `c._S` / `c._cast` pick whichever exists; tests run on the installed version |
| 8 | a 227,840-triangle noisy part: 316 MB STEP, one piece killed by the system (memory) | 2 | recorded as a limit; memory-aware slicing queued |
| 9 | a face valid in memory, invalid after a STEP round trip (below): the whole S99 piece fell back to 9,474 facets | 3 | the round trip is checked and the region rebuilt as facets where one can be blamed; **otherwise tiny invalid faces are removed and the solid sewn again (`_heal_tiny_invalid`): S99 piece 1 now 4,102 faces** |

## 3. What was probed today
**Every per-face call the app makes, timed on every face of the S99 piece that hung** (1,467 faces; each run in its own
process with a time limit, so a hang would show as the face it stuck on):

| call | total | slowest face |
|---|---|---|
| `BRepCheck_Analyzer` | 0.7 s | 0.03 s |
| `SurfaceProperties` (area) | 0.8 s | 0.04 s |
| centre of mass projected onto the surface | 0.8 s | 0.04 s |
| bounding box | 0.0 s | 0.02 s |
| `ShapeFix_Face` | 0.7 s | 0.04 s |
| the mesher with our floor | 1.0 s | 0.22 s (the old runaway face) |

So the mesher was the only per-face call that could run away; the others are all milliseconds. The mesher with the floor is
deterministic (4 runs, same 71,690 triangles, same area to 4 decimals) and takes 1.8 s for the whole piece.
Whole-shape operations (sewing, unify, fuse, STEP write and read) ran in 20 to 30 s on the 10,000-face stitched S99 and have
no limit of their own: the hard stop (row 6) is what covers them.

**A face that is valid in memory and invalid after the STEP file** (S99 piece 1, row 9): a needle-shaped patch, 6.9 mm long
and 0.005 mm wide (area 0.01 mm²), whose edges carry tolerances of 0.037 and 0.045 mm after sewing: wider than the face itself,
so reading it back, OpenCASCADE calls it invalid (rule 3). The repair loop could not say which region it belonged to, gave
up, and the whole piece became facets (9,474 faces). Fixed by removing such tiny invalid faces and sewing again (SLICE_STITCH.md section 4b); the log now says why a round trip failed, and `TOSTEP_DUMP_ROUNDTRIP=<path>` keeps the failing file.

## 4. Still open (not guarded)
* **Memory** (rule 2 of the stress case): no limit on a STEP read or a Boolean; slicing does not yet estimate a piece's memory.
* **Booleans**: voids and the stitch fuse check the volume afterwards (1 %), but a Boolean that never ends is only covered by
  the hard stop.
* **The hard stop falls back to facets**, which is accurate and closed but heavy; a better fallback (the same fit with the
  checks that stick left out) is a later improvement.
* **OCP versions**: only the version installed here has been tested; each OCP release can rename a call.
