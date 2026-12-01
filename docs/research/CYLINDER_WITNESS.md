<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# The cylinder witness (0.11.5-wip, TODO C1)

Classic looks for flat faces first. On a CAD mesh a hole or a fillet is a ring of long thin flat facets, and each
facet passes the flat test, so a 64-segment hole came out as 39 flat strips and 19 NURBS patches. The fix: before
the flat-face search, cut the mesh at a few heights, look for round runs in the cut outlines, and keep the facets on
those cylinders out of the flat search so the cylinder fitter gets them.
Code: `tostep/plugins/mesh2step/witness.py`, called from `classic.convert` before both `find_planes` calls; the
smooth-component split in `_layout_regions` keeps each witnessed cylinder as its own component.
Tests: `tests/test_witness.py` (8).

## How it works

1. For each axis, sections at 25 %, 50 % and 75 % of the length.
2. In each section loop, round runs: a whole loop that is a circle (`profile2d._round_fit`), or curved runs of at
   least 60° (`_segment_loop`).
3. For each run, the facets that are square to the axis (within 2°), have every corner within the tolerance of that
   cylinder, and face along its radius. At least 6 of them.
4. **Four checks that a real cylinder passes and a lookalike does not** (each found by a failure, below):
   * the band is taller along the axis than a band on a sphere of that radius could be, 4·√(r·tol);
   * it is at least 3 facet-widths tall (on a sphere or torus the band is about one facet tall);
   * its facets cover at least 45° of the circle (not a sliver along an edge);
   * **it ends at sharp edges** (80 % of its end edges at the sharp-edge angle or more). A wall that blends
     tangentially into a round is left to Classic as before.
5. The facets are claimed (kept out of the flat search) and logged:
   "1 round wall(s) witnessed by sections (r 4 along z): their 256 facets kept for the cylinder fit…".

Never on scans (`scan_noisy`), never in faceted mode, never with primitives off. Off: `cyl_witness = false` (page,
Advanced), `--no-cyl-witness`, `TOSTEP_CYL_WITNESS=0`. `TOSTEP_WITNESS_VERBOSE=1` logs every rejected circle and why.

## What went wrong on the way (kept, because each check above came from one)

* **Sphere**: sections through a sphere are circles too, and a band of facets round the equator passed. Output was
  unchanged (the sphere fitter still won), but the log said "round wall witnessed". → the height and facet-width
  checks.
* **The golden knob, 69 → 110 faces**: the knob's bottom edge has a row of tiny facets that sit on the circle of its
  revolved round. → the 45° coverage check.
* **The knob again, 69 → 1,021 faces**: its base wall is a true cylinder, but it runs tangentially into the round
  above it. Claimed, the cylinder fitted, but OpenCASCADE could not build the faces where it met the round (4 failed
  the geometry check and went to triangles). → the sharp-ends check. The knob is back to 69 faces, identical to
  before. Joining a witnessed cylinder to a tangent round is left for later.

## Measured (Classic, witness off → on; CAD-style STLs, `c1_witness.py`)

| Part | Faces off → on | Time | Max deviation (mm) |
|---|---|---|---|
| block with hole @64 | 58 (19 NURBS) → **7** | 1.1 → 0.3 s | 0.016 → 0.002 |
| block with hole @24 | 54 → **7** | 0.4 → 0.3 s | 0 → 0.008 |
| cylinder @64 | 130 → **3** | 1.0 → 0.4 s | 0 → 0.004 |
| cylinder @24 | 50 → **3** | | 0 → 0.021 |
| box with 3D fillets @64 | 30 → **10** | | 0.005 → 0.006 |
| box with 3D fillets @24 | 52 (2 facet regions) → **10** | 1.2 → 0.3 s | 0.010 → 0.006 |
| plate with slot, L bracket | unchanged (14, 13) | | unchanged |
| sphere @64, @24 | unchanged (2) | | unchanged |
| golden knob | unchanged (69) | | unchanged |

Golden benchmark: all inside limits; its `cylinder` case went from 98 faces to 3.

## Honesty ledger

* Synthetic CAD-style parts and the golden set only; **no real exported STL** was tried.
* "0 deviation" before means the flat strips sat exactly on the facets; the cylinder after is the true surface, so
  its distance to the facets is the chord sag, inside the tolerance.
* A witnessed cylinder that runs tangentially into a round is skipped, not solved.
* Axes are x, y, z only; a hole drilled at an angle is not witnessed.
