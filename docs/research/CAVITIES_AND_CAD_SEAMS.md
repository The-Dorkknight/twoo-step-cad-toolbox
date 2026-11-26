# Inside surfaces, and seam lines on CAD meshes (24 November 2026)

*Twoo STEP CAD Toolbox 0.11.4. Two questions from the author: can the seam lines found on scans (FACET_CLEANUP.md
section 5) be found on CAD meshes too; and, "our tool has only ever been run on exterior mesh surfaces: how would a mesh
with interior and exterior fare?"*

## 1. Seam lines on CAD meshes

The seam finder had been switched on for scans only, because a coarse CAD cylinder's facet rows are long, straight,
shallow creases, exactly what it looks for. Run on CAD meshes with it switched on:

| mesh | seam edges found (first rule) | after the flat-facet guard |
|---|---|---|
| cylinders of 96, 128 and 360 facets round, subdivided 0.5 to 1 mm | 0 | 0 |
| cylinder of 48 facets round, subdivided 0.5 mm | **768 (wrong: its facet rows)** | **0** |
| cylinder of 24 facets round, subdivided 0.5 mm | | 0 |
| spheres (icosphere 4 and 6), a subdivided box, the golden knob | 0 | 0 |
| clean CAD tube with a 0.08 mm parting ridge | 308 (right) | **308** |
| the same with a 0.03 mm ridge, and without one | 0 | 0 |
| noisy two-shell tube (a scan) / noisy plain tube | 306 / 0 | 306 / 0 |
| S99 pieces | 2 and 3 seams | unchanged |

A facet row of a coarse cylinder runs between two **exactly flat** facets; a real ridge, even on a clean CAD tube, has
flanks that bend a little (about 0.02 degrees there). So an edge whose parallel neighbours are flat to 0.005 degrees is now
taken for a facet edge, not a seam (`seams.FLAT`; 0.5 and 0.05 degrees both also threw out the CAD ridge). With that,
**seam lines are looked for on every mesh** (`seam_lines = auto`; `off` still turns them off). The golden gate is unchanged.
The margin between "exactly flat" (about 1e-6 degrees) and the ridge's flanks (0.02) is narrow on a synthetic part; a CAD
mesh with very finely subdivided flat facets beside a crease is the case to watch.

## 2. Inside surfaces: what happened, and the fix

Four test parts, converted whole and sliced in 2 (Ladder engine, auto; 2 cores):

| part | before: whole | before: sliced | **now: whole** | **now: sliced** |
|---|---|---|---|---|
| box with a sealed box-shaped cavity (CAD) | 2 solids, cavity filled: **+66.7 %** | 2 solids, +66.7 % | **1 solid with a cavity, +0.00 %** | **1 solid with a cavity, +0.00 %** |
| cylinder with a sealed spherical cavity (CAD) | 2 solids, cavity a solid ball: **+15.4 %** | 1 solid, **cavity lost: +7.8 %** | **1 solid with a cavity, -0.09 %** | **1 solid with a cavity, +0.01 %** |
| the same, sliced straight **through** the cavity | | (refused: "piece 1 is not a closed mesh after the cut") | | **1 solid with a cavity, +0.03 %** |
| tube with a bore right through (CAD) | 1 solid, +0.04 % | 1 solid, +0.03 % | unchanged | unchanged |

**A bore that runs through was always fine**: its inside surface is one surface with the outside. **A sealed cavity was
not**: as a mesh it is a second closed surface inside the first, and every closed surface became a solid of its own (the
right reading for an assembly of separate parts), so the cavity was written as a **second, filled solid**; sliced, it was
lost at the stitch, and a cut through it could not be capped (the cavity's section was capped together with the outside's
and the two caps overlapped).

**Fix 1, `voids.py`: nesting depth, as a slicer reads it.** When the STEP is written (every engine writes through
`classic.write_step`), each solid is checked against the others: inside one other solid, it is a cavity; inside a cavity,
material again (a rattle's ball); and so on. Each material solid has the cavities directly inside it cut out of it (an
OpenCASCADE Boolean cut, giving one solid with an inner shell), and the cut is kept only if it is valid and the volume is the
outer one minus the cavities' to 1 %. "Inside" means the boxes nest and none of up to 24 corners of the inner solid is
outside (at least one inside; or its centre, when all its corners lie on the outer surface, as a half-cavity's do in a
sliced piece). The surfaces' orientation in the file is not used: loading the mesh turns every closed surface outwards.
Parts side by side, or touching (the golden "stepped" block), are untouched.

**Fix 2, slicing: each closed surface is cut and capped on its own.** A cut through a cavity now gives each piece an outer
half and a half-cavity; the cavity rule makes each piece a cup when it is written, and the stitch joins the cups (sewing
gives the outside and the cavity as two solids; the Boolean union joins them into one hollow solid).

Tests: `tests/test_voids.py` (box in box, a rattle keeps its ball, parts side by side stay separate, a hollow box mesh
converts to one hollow solid).

### A stress case that does not convert well: a dense, noisy part with a sealed cavity
A cylinder with a sealed spherical cavity, 227,840 triangles, with 0.01 mm of noise, converted as a scan (an optical scan
cannot see a sealed cavity, so only a CT scan or a CAD export has one; this is a stress test). **Whole:** 542 of 737 patches
missed the tolerance on the first pass, almost everything stayed as triangles, the STEP was 316 MB and the run hit its
28-minute limit while checking the result. **Sliced:** one piece was killed by the system (exit -9: out of memory, two
heavy pieces side by side in 8 GB) and the job fell back to converting whole. This is the fitter and its memory on a small,
noisy, enclosed sphere, not the cavity rule; it is written down here as a limit. Worth doing about it: estimate a piece's
memory before running pieces side by side, and run them one at a time when two would not fit.

## 3. The OpenSCAD converter: does it invert, or make clean cavities? (24 November 2026, afternoon)

The SCAD converter rebuilds OpenSCAD's CSG tree as exact OpenCASCADE geometry, so a `difference()` is a real Boolean cut.
What comes in as a mesh does not go that way: a `polyhedron()`, and anything OpenSCAD has to render (an imported STL, such
as a TinkerCAD export; minkowski; surface). Hand-written `.csg` files (no OpenSCAD needed), converted:

| model | before | now |
|---|---|---|
| `difference()` of two cubes (sealed cavity) | 1 solid with a cavity, exact | same |
| `difference()` of two spheres (hollow ball) | exact | same |
| rattle: hollow cube with a ball inside | 2 solids (shell, ball), exact | same |
| a tiny cube `union()`-ed inside a solid | absorbed, exact | same |
| `polyhedron()` minus a `cube()` | exact | same |
| `polyhedron()` with a sealed cavity, inner faces facing in (correct) | **2 solids, cavity filled: +67 %** | **1 solid with a cavity, exact** |
| `polyhedron()` with a sealed cavity, inner faces facing out (wrong) | **2 solids, cavity filled: +67 %** | **1 solid with a cavity, exact** (logged: faces point the wrong way) |
| `polyhedron()` with two specks inside, TinkerCAD-style | **3 overlapping solids** | **1 solid, specks absorbed, exact** |

**It never inverted**: nothing came out inside out. CSG cavities were always clean. The fault was the same as in the mesh
converter: `polyhedron_solid` made each closed surface a solid of its own and turned it outwards, so a cavity became a
filled solid and specks became overlapping solids.

**Fix (`scad2step_core._nested_solids`).** The closed surfaces of a polyhedron (or rendered mesh) are found and their
direction **in the file** read: the polyhedron keeps it (OpenSCAD's faces run clockwise seen from outside; a rendered OFF file
runs the other way, and is read that way). Inward-facing surfaces are cavities and are cut out. Outward-facing surfaces are
material and are fused, except one sealed inside another: if it is tiny (under 1 % of the volume round it) it is a speck left
inside and is absorbed; bigger, it is taken as a cavity with its faces the wrong way round, which is how a slicer reads it and
how the mesh converter reads it (it cannot see direction: loading turns every surface outwards). **So the same file gives the
same part in both converters.**

**The mesh converter on the same cases** (STL files): a correct cavity, a wrong-facing cavity: 1 solid with a cavity,
exact; two specks inside (12 triangles each): removed by the clean-up before conversion (a closed piece under 20 triangles
and small next to the part counts as a speck), exact. A bigger closed fragment (over 20 triangles and over 0.1 % of the
part's area) would survive the clean-up and become a small cavity: TinkerCAD's micro-meshes are usually low-poly, so this
should be rare, but it is the case to report if it shows.

Tests: `tests/test_scad_cavities.py` (difference cavity; polyhedron cavity facing in and facing out; specks absorbed).
