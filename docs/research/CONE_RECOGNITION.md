# Experimental cone recognition, and the question before a conversion (0.11.8-wip, 1 December 2026)

Follows [OUTSTANDING_FIXES.md](OUTSTANDING_FIXES.md) (item 1). Code: `tostep/plugins/mesh2step/cones.py`. Tests:
`tests/test_cones.py` (9). Golden: `frustum-cones`, `chamfer-cones`, `cone-cones`. Linux, 2 cores.

## What the user sees
Like the "this looks like a 3D scan" question: before a surface conversion the page looks at the mesh, and when it finds
full-ring cones it asks **"Cones: classic or experimental?"**, listing what it found (e.g. "105° along z, r 3–6.93 mm",
the included angle as CAD gives a countersink). Classic is preselected. Settings → *Cones (countersinks, chamfers)*:
Ask me when found (default) / Classic / EXPERIMENTAL cone recognition. CLI: `--cone-mode classic|experimental`
(default classic; the CLI never asks). Parameter `cone_mode`.

## Why the old code could not see cones (summary of OUTSTANDING_FIXES.md)
The lathe finder fits its profile to mesh corners (a CAD cone has them at 2–3 heights), its axis estimate degenerates on
one band of triangles (it chose a horizontal axis for an upright cone), and its meridian cut returns nothing on a one-band
frustum. Classic's own primitives are only cylinders and spheres, so chamfers came out as spheres.

## Method (density-independent, all NumPy)
1. Along each of x, y, z: facets that are neither walls (|n·axis| < 0.02) nor flats (> 0.995), grouped into connected
   bands whose normals make the same angle with the axis (within 0.5°).
2. Axis line: seen from along the axis, each facet normal points at it; least-squares intersection of those 2D lines.
3. Radius of every corner against its height must be one straight line (r = a + b·h, |b| > tan 1°), every corner within
   the tolerance of it measured across the cone's line, going 300°+ round.
4. The band must end at sharp edges (the cylinder witness's rule): refuses a constant-angle row of a torus.
5. The roughing stage's own checks (`rough._claim`: corners, middles, facing) and its `rough._simplify` turn the straight
   profile into an exact `Geom_ConicalSurface`. A cone that runs to its tip stays a lathe surface of that straight line
   (an exact cone in shape, but CAD shows it as a surface of revolution; the builder avoids a face through an apex).
6. Facets are claimed before the flat-face search (a countersink's strips are each exactly flat) and handed to the face
   builder as known lathe shapes; the component's cylinder/sphere fit is skipped for them.

## Results
| Part (96 sections) | Classic | Experimental | Worst point ÷ tol |
|---|---|---|---|
| countersunk plate (box with a countersunk hole) | 103 faces, 1.7 s | **8 faces, 0.7 s** | 0.1 → 0.1 |
| frustum | 98 faces | **3 faces** (2 flats, 1 cone) | 0.0 → 0.3 |
| cylinder with 45° chamfers | 7 faces, chamfers as 4 spheres | **5 faces**, 2 true cones | 1.0 → 0.3 |
| cone to its tip | 11 faces, 1.93 % light, volume check fails | **3 faces**, volume check passes | 12.4 → 1.1 |
| overhang_test.3mf (real), knob, torus, sphere, cylinder, box | — | **unchanged** (nothing found) | — |

Cost: recognition 0.01–0.04 s per part in the conversion; the page's quick check about 1 s at 327,000 triangles on
this machine (skipped above 400,000; the button reads "Looking at the mesh…" meanwhile).

## A lesson on the way: partial bands
The first version accepted bands covering 60° (like the cylinder witness). On the real overhang test it found 4 small
partial cones (2 mm arcs, 0.5 mm tall, on the numerals), which Classic had already covered with cylinders and spheres
inside the tolerance. Claiming them split faces: **227 → 239 faces** (Ladder 202 → 208), deviation unchanged. Full rings
only (300°+) since then: the overhang test is untouched, and every real cone case above is still found. A countersink at
a slot's round end (half a ring) is therefore left to Classic for now.

## Not done or not tested
- Axes other than x, y, z (a tilted countersink): not found.
- Partial rings (slot ends, a chamfer on a rounded corner of a plate): left to Classic.
- Not tried on real exported CAD STLs, a 7th-gen i3, Windows or macOS. Scans are never offered it (scan rules skip it).
- Quad patches and v2 do not use it (they don't use Classic's primitives).
