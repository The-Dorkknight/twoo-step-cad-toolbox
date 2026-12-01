# Four meshes the app may be blind to (1 December 2026)

Built by `tools/blindspots.py`, run with `tools/guard_matrix.py` on Linux, 2 cores: Classic, Staged and Ladder, plain
and with experimental cone recognition, **three runs each** (timings below are those three). Volumes of every STEP
matched the mesh within 0.02 % (no volume-check failures).

| Part | Classic | Ladder (Quick) | Staged | Verdict |
|---|---|---|---|---|
| **threaded rod** (6 turns, 6,028 triangles) | **74 / 77 / 81 s**, 2,222 faces, 645 facet regions, worst point 5.2 × tol, 73 % exact | **45 / 46 / 50 s**, 2,222 faces, 635 facets, 5.2 × | **67 / 70 / 75 s**, 3,427 faces, 645 facets, 5.2 × | **Real blindspot** |
| **hollow housing** (fillets, cavity, obround slot) | 2.6 s, **88 faces, 6 left as facets** ("6 faces failed the geometry check") | 1.3 s, 44 faces, 0 facets | 1.2 s, **28 faces**, 0 facets | **Blindspot in the default engine** |
| **tilted countersink** (30° off all axes) | 1.9 s, 13 faces, the cone is **5 NURBS** | same | same | Tilted cones missed (cones.py looks along x, y, z) |
| **spur gear** (24 teeth) | 2.5 s, 123 faces (24 NURBS at the roots) | **0.9 s, 99 faces, no NURBS** (roots as arcs) | 2.6 s, 123 | Fine; Ladder best |

Experimental cone recognition changed nothing on any of them (it found nothing; the countersink is tilted), and added no
measurable time (differences ≤ 0.2 s, inside the run-to-run noise of about ±5 %).

## What each shows
1. **Threaded rod: the worst result of the whole programme.** 45–80 s for a 6,000-triangle part, about 640 regions kept as
   triangles, 2,200 faces, and the worst point 5.2 × the tolerance (the volume still matches, so the volume guard is
   silent; a worst-point warning would not have been: it is the one case where the "over 5 × tol" candidate fires on a
   real failure). A thread is a screw motion: the lathe finder drops it on purpose (`pitch` over 5 % of the scale),
   nothing else claims it, and the flats of the ridge become one planar face per triangle. A helical surface needs its
   own rung (sweep one section along a helix); until then the right answer is a warning that says "this looks like a
   thread: faceted is expected" and a fast route to it, not 75 seconds of fitting that ends in facets anyway. On a 7th-gen
   i3 at 5 × slower this is **6 minutes** for a part the size of a coin.
2. **Hollow housing: Classic, the default, is worst.** It finds the 8 round walls (witness) but then "6 faces failed the
   geometry check" and are kept as facets: 88 faces against Staged's clean 28. Ladder's slab route gives 44 (arcs and
   straight walls drawn in more pieces). The same part, three answers; Staged's is the one a CAD user wants. The facets
   are exact, so nothing is wrong, but it is exactly the "make a CAD user redo it" outcome this project exists to avoid.
3. **Tilted countersink.** The cone is five NURBS faces (within 1.1 × tol, volume right), not a cone. Cone recognition
   searches x, y and z only. A tilted axis needs the axis from the facet normals (step 2 of the method already computes a
   line from normals; on a tilted band it would need the 3D version).
4. **Spur gear.** No blindspot. Ladder is fastest and cleanest. Classic's 24 NURBS faces are within 0.1 × tol but are the
   roots, which Ladder draws as arcs: shown as a trade-off, not a fault.

## Ranked additions to the to-do list
1. Threaded / helical parts: detect a screw motion (the lathe finder already measures `pitch`), warn, and either skip the
   futile fitting or add a helical-sweep rung. Biggest time and quality loss measured.
2. Classic's "faces failed the geometry check → facets" on a shelled housing: find which 6 faces and why (round walls
   trimmed by neighbouring fillets?). Ladder and Staged avoid it.
3. Tilted-axis cones (3D axis from the normals).
4. The worst-point warning (> 5 × tol): now has a real catch beyond the cone and the Staged knob (the thread).

## Not done
Only four parts, synthetic, one machine. No change was made to the converter for these findings.
