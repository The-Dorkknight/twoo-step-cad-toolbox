<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# The slab route (0.11.5-wip, TODO B1)

A prismatic part (every facet flat to one axis or square to it: plates, brackets, blocks with holes, stepped parts)
is cut into slabs between its flat levels, each slab drawn as a cross-section with true arcs and circles and
extruded, the slabs fused and their shared faces merged. Ported from Unslice ([LESSONS_FROM_UNSLICE.md](LESSONS_FROM_UNSLICE.md) §2).
Code: `tostep/plugins/mesh2step/slabs.py`; tests `tests/test_slabs.py` (6).

## How it works

1. **Is it slabs?** Every facet's normal must be along the axis (within 1e-6 of cos) or square to it (sin ≤ 1e-3),
   with at least 99.95 % of the area on those facets. Z is tried first, then the other two. A scan never passes
   (no exactly flat levels).
2. **Levels**: the distinct heights of the vertices along the axis (at most 400; at most 60 slabs).
3. **One section half-way between each pair of levels** (`profile2d.section`); neighbouring slabs with the same
   section (symmetric difference under tolerance) are grouped into one.
4. **Each section → a face** with the smooth sketch (lines and arcs, a hole that is a tessellated circle becomes a
   circle), extruded. Each slab's volume must match area × height within 0.5 % (plus tol × length × height).
5. **Fuse** (fuzzy, 1 % of tol), **unify** (merge faces that ended up on one surface), shape fix.
6. **Check**: mesh → STEP within the tolerance and STEP → mesh within the tolerance plus the chord sag of the
   arcs; otherwise the route gives up and the part goes on to the normal engine with nothing changed.

Where: first thing in the Ladder engine (Quick, Draft, and Standard when Quad patches does not take the part).
Off: `slabs = false` (page, Advanced), `--no-slabs`, or `TOSTEP_SLABS=0`. `TOSTEP_SLABS_VERBOSE=1` logs why a part is
not slabs.

## Bug found on the way: holes in profile faces were wound like outlines

`profile2d._face` (also used by the existing Profile / Extrude mode) gave every inner loop the outline's
orientation, so a face with a hole measured outline area + hole area and failed the geometry check; fusing such
slabs gave 3 solids and 25 faces for a bracket. Each loop is now oriented from where the face's infinite point is
(`_orient`, `IntTools_FClass2d`). Bracket: 13 faces, one solid. Test
`test_profile_face_with_holes_has_the_right_area`.

## Measured (CAD-style STLs: solids built in OpenCASCADE, tessellated as an exporter does; `b1_parts.py`)

Faces in the STEP, Classic against Ladder (with the slab route), at 64 and 24 segments per circle:

| Part | Classic | Ladder | Route | Max deviation (mm) |
|---|---|---|---|---|
| block with hole @64 | 58 (39 flat + 19 NURBS), 1.0 s | **7** (6 flat, 1 cylinder), 0.3 s | slabs | 0.016 → 0.002 |
| block with hole @24 | 54, 0.4 s | **7**, 0.3 s | slabs | 0 → 0.006 |
| cylinder @64 | 130, 1.0 s | **3**, 0.6 s | slabs | 0 → 0.004 |
| cylinder @24 | 50 | **3** | slabs | 0 → 0.013 |
| L bracket, 3 holes | 13 | 13 | slabs | same |
| plate with slot | 14 | 14 | slabs | same |
| box with 3D fillets | 30 / 52 | 10 / 10 | prismatic (not slabs, correct) | |
| sphere | 2 | 2 | lathe (not slabs, correct) | |

A stepped part (an L profile with a hole in each tier and a counterbore): 3 slabs fused back to ≤ 13 faces, no NURBS.
(Classic with the new cylinder witness, CYLINDER_WITNESS.md, now also gets 7 and 3 on these.)

## Honesty ledger

* **Synthetic parts only. No real exported CAD STL was tried**: please send a few (plates, brackets, stepped parts).
* Not tried: prismatic along a tilted axis, two axes at once (a part drilled from the side), nearly-flat levels
  (a CAD exporter writing 9.9999 and 10.0001), very many levels (stops at 400 / 60).
* The fuse time model in the log line is a guess (BATCH_A.md).
