<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Slice it, convert the pieces side by side, stitch them back (research note, 20 November 2026)

**Asked because** a converter that keeps one core busy leaves most of a laptop idle: the real S99 scan showed 15 % on the CPU
monitor while the fans roared. *"Is there a way of slicing the model into multiple STLs via a plane cut, then having each STL run
on a different core, then glued together when finished?"* This note is the answer, built (`splitrun.py`), with a cheap test bench
(`slicebench.py`, `tools/slicebench.py`). All times: the 2-core Linux test machine.

## 1. How it works
1. **Decide once, for the whole part.** The tolerance (5 in 10,000 of the diagonal unless one is set) and the scan answer
   (scan rules or not) are worked out on the whole mesh and handed to every piece. *Not* decided once: each piece still chooses
   its own route and its own sharp-edge angle (one piece of the bench bar chose 14°).
2. **Cut.** Planes across the longest axis, each near the place where an equal share of the triangles ends, moved (within a third
   of a piece) to the quietest spot: few triangles crossing the plane (a thin neck, a small cap), no big flat face facing along
   the axis lying in it, and the least scanner roughness (neighbouring triangles nearly parallel, spread over a few triangle
   rows so the middle of a clean stretch beats its edge). A mesh that is not closed goes through the scan clean-up first so the cuts can be capped.
3. **Cap.** Each piece is closed with a flat cap; both sides of a cut get *the same cut points* (tested to 1e-9 mm), so the two
   edges to be sewn start from the same polyline.
4. **Convert the pieces**, each in a worker process of its own, with the pieces' log lines passed through (`[piece 2/4] ...`), a
   heartbeat every 30 s, and a progress bar for all of them. How many run at the same time: **one on a slow computer** (two cores
   or fewer, under 6 GB of memory, or the Potato profile), otherwise one fewer than the real cores (and one per 3 GB). A piece
   dies within two seconds of the job that started it being cancelled.
5. **Stitch.** The flat cap faces (a flat face along the axis whose corners all lie in a cut plane to the tolerance) are taken
   off each piece's STEP; what is left is sewn across the cuts at 2.5 times the tolerance (6 and 15 times if that leaves anything
   open); faces that continue across a seam (a flat band, a cylinder) are merged again. If it will not seal, the pieces are written
   as separate solids and the log says so; if a piece fails or the cut cannot be capped, the mesh is converted whole instead.
6. **Check once at the end** against the whole mesh: closed solid, volume, deviation.

## 2. The test bench
A square bar, 152 x 20 x 20 mm, 18,000 triangles at `--quick` (40,000 by default), so a run is minutes on a slow machine:

![The bar and the first results](images/slice-stitch-bench.png)

* **Three organic bands** (24 mm each): a smooth random bulge (about 0.25 mm, three tolerances) plus scanner noise (0.05 mm), both
  fading to nothing at the band's ends. Outside them the faces are flat and the edges sharp.
* **Four alignment bosses**, one on each clean band, on a different face each time (top, +y, bottom, -y): a flat-topped round
  boss 1 mm high (2 mm plateau, 4 mm foot). A piece that came back shifted, turned or flipped would put a boss in the wrong place.
* **Cuts in the middle of each organic band**: the worst place there is (the seam runs through the roughest surface). (The planner
  steers to the clean stretches instead: for this bar it chooses x = 48.0, 88.8 and 104.0, the middle of a clean band, the end
  of the last organic band and the middle of the next clean one; the first cut had a third of a piece of room to move, so it
  cannot always reach a clean band's middle.)
* **Checks:** one closed valid solid; volume within 1 % of the input's; the input scan's distance to the STEP in the clean
  bands (limit three tolerances), in the organic bands, and in a window of 2 mm each side of every seam (the seam must not be
  rougher than the bands around it); and the place of each boss's plateau in the result (area-uniform samples of the STEP, the
  centre of everything over 85 % of the boss's height), error limit 0.25 mm.

## 3. Results (the quick bar, 18,428 triangles, tolerance 0.078 mm)
| | whole (Classic) | sliced, one piece at a time | sliced, two at a time |
|---|---|---|---|
| wall time | 402 s | 349 s | **226 s** |
| faces in the STEP | 18,428 (all facets) | 8,451 | 8,451 |
| closed valid solid | yes | yes | yes |
| volume against the input | | +0.020 % | +0.020 % |
| clean bands, mean / max deviation | 0.0006 / 0.0101 mm | 0.0012 / 0.0884 mm | 0.0012 / 0.0812 mm |
| organic bands, mean / max | 0.0008 / 0.0702 mm | 0.0059 / 0.1550 mm | 0.0058 / 0.1806 mm |
| around the seams, mean / max | 0.00002 / 0.0158 mm | 0.0023 / 0.1119 mm | 0.0023 / 0.1134 mm |
| the four bosses, error | 0.073, 0.106, 0.023, 0.059 mm | 0.083, 0.042, 0.023, 0.090 mm | 0.056, 0.030, 0.015, 0.047 mm |

The pieces took 38, 105, 103 and 68 s (one at a time) and 42, 111, 120 and 82 s (two at a time, sharing two cores). The sewing
tolerance of 2.5 times the fit tolerance (0.194 mm) was enough in both runs. The result is the same file (same face counts) however
many pieces run at once.

**Read these honestly.** (1) The whole bar ended as an *exact faceted solid* (one face per triangle, 18,428): the Classic engine
gave up on the organic bands and wrote every triangle, which is exact (deviation 0.0008 mm) but not CAD. The sliced result is half
the faces but is *not* a clean CAD bar either (8,451 faces; its counts of planes and cylinders are the pieces' sums less the caps
and so only approximate); the comparison of face counts says "slicing did not make it worse", not "slicing made it good". (2) On
two cores, two at a time is 1.8 times faster than one at a time and 1.8 times faster than whole; on eight threads the gain is
unmeasured here. (3) The deviations in the sliced result are larger than the whole one's but all within the 0.078 mm tolerance
except the worst organic points (0.15 to 0.18 mm, bulge peaks).

## 4. What slicing costs
* **Seams.** A face that crosses a cut is two faces with an edge between them unless the merge step joins them (flat faces and
  cylinders do; freeform patches do not).
* **Per-piece decisions** (route, sharp-edge angle) can differ between pieces.
* **A flat face lying exactly in a cut plane** would be taken for a cap: the planner steers away from them, but a hand-chosen cut
  through a flat step face would lose it.
* **Whole-shape steps stay whole.** The write-and-read-back check (71 % of the real S99 run here) now runs on each piece, which is
  small, and once more for the stitched solid.

## 4a. The first real run: S99 (20 November 2026, the author's laptop)
The author ran the real S99 scan (620,944 triangles) sliced into 2 pieces, 2 at a time. The preview no longer missed walls, but:
**669 s against 428 s whole**, and *"the pieces would not sew into one solid; they are written as separate solids"* (sewing at
0.20, 0.49 and 1.2 mm each left one open shell; 290 cap facets taken off). The bench had passed because its bar (18,000 to 40,000
triangles) is too small for the scan preparation to run; with the bench set to scan mode it failed the same way. Causes and fixes:

| Cause | Measured | Fix |
|---|---|---|
| Each piece ran the light Taubin denoise itself; it moves the fresh cut edge along the axis | bench bar: one side -0.234 mm, the other +0.278 mm, so up to 0.5 mm apart (sewing tolerance 0.19 mm) | the scan is denoised and reduced **once, whole, before the cut** (`splitrun.prep_whole`); pieces get only the edge-keeping smoothing, cut-plane points pinned (`TOSTEP_PREPPED`, `TOSTEP_PIN_PLANES`) |
| Each piece was reduced to the whole part's budget (150,000 triangles) | 2 pieces: 300,000 triangles fitted against 150,000 whole | the reduction is done before the cut, so the pieces share the budget |
| The cap test (flat, facing the axis to 0.999) missed tiny tilted facets on the cut | bench pieces: 3 to 7 per cut, 0.004 to 0.73 mm², normals up to 60 degrees off | a face counts as cap if its corners (and, if curved, 9 points of its surface) lie within the tolerance of the cut plane |
| Sewing left a thin gap on the cut (real S99: one side a straight 13.5 mm edge, the other the curve, 0.26 mm apart) | 3 free edges, all in the cut plane | a gap lying wholly in a cut plane is closed with a flat face, then sewn again |
| Sewing failed with nothing better to try | 3 sewing passes on 28,000 faces: about 140 s | sewing at 2.5 and 6 times the tolerance, then a **Boolean union** of the closed pieces (fuzzy tolerance 2 x tol) |
| A piece outlived its job | here: half an hour after the job was killed | the parent watch is a separate tiny process (a thread cannot run while OpenCASCADE holds the interpreter lock) |

After the fixes, the bench in scan mode (40,500 triangles, 4 pieces, 2 at a time, 2 cores): **one closed valid solid** in 287 s,
24,263 faces (all facets: the bar's pieces ended all-facet), bosses **0.044 to 0.078 mm** from true, seams mean 0.046 mm against
0.042 mm in the organic bands. It misses one bench limit: the clean bands are 0.30 mm off at worst (limit 0.233), because the
scan denoise itself rounds the bar's sharp corners (corner points move up to 0.40 mm, measured on the bar alone); a whole
conversion in scan mode runs the same denoise. The old cap test and the per-piece denoise are covered by tests
(`tests/test_slice.py`).

**The real S99 with these fixes (here, 2 cores, 2 pieces 2 at a time):** the pieces were now 75,184 and 75,896 triangles (before:
259,916 and 363,320), converted in 165 s and 276 s; the job took 452 s. It still did not seal: after sewing, three free edges were
left, all exactly in the cut plane, two of them 13.5 mm long and 0.26 mm apart (one piece had fitted that stretch of the outline
as a straight edge, the other followed the curve). The Boolean union gave one solid that was not closed. **Fix: a gap left after
sewing whose every point lies in a cut plane is closed with a flat face bounded by it** (a hole anywhere else is never filled).
Result: **one closed valid solid**, still sealed after writing and re-reading the STEP; volume 17,848.5 mm³ against the scan's
17,834.4 (+0.08 %); against the raw scan mean 0.018 mm; within 2 mm of the seam mean 0.018 mm and worst 0.14 mm, the same as
elsewhere (mean 0.018, 99 % within 0.10 mm; the worst point, 0.55 mm, is 74 mm from the cut). For comparison the author's whole
conversion: 428 s on his laptop, mean 0.023 mm. Not yet run on his laptop with this build.

## 5. Not done
* **A laptop with real cores.** Everything except section 4a is the bench on a 2-core machine; S99 sliced has been run once, by the author, before the fixes.
* The planner found the clean stretches of the bar only after a first version counted crossings alone (it could not tell a
  rough band from a clean one on an even mesh, and the test said so).
* A cut that is not across an axis (a tilted plane, a curved neck), and a cut chosen by looking at the shape rather than counting.
* Patch fitting by workers without cutting (the fitting stage is only 21 % of a run).


## 4b. The run that sat on one core for 30 minutes (24 November 2026, evening)

The author's sliced S99 on an 8th-gen i5 (4 cores, 8 threads): both pieces started side by side, piece 2 finished in 150 s,
then one thread ran at 100 % (moving from core to core, which is the scheduler, not a second thread) for over 30 minutes with
the progress at 88 %, "measuring against the mesh". Reproduced here exactly (piece 1 stuck for 15 minutes before it was
stopped); a stack sample showed it in `_faces_not_drawn`, meshing the whole shape. Meshing each of the piece's 1,467 faces
alone with a 5-second limit found one: a lathe face (SurfaceOfRevolution) of 15.3 mm², one wire of 172 short edges, a
160-pole profile. OpenCASCADE's mesher refines it without end at 0.016 mm. Settings tried on that face:

| mesher setting | that face | the whole piece | measured deviation of a normal piece |
|---|---|---|---|
| as before | over 60 s (never finished) | never finished | mean 0.0225, max 0.136 mm |
| smallest element 0.25, 0.5 or 1 x the deflection | over 90 s | over 90 s | |
| **smallest element 2 x the deflection** | **0.2 s** | **0.85 s** | **mean 0.0224, max 0.137 mm** |
| surface control off | 0.47 s | 1.1 s | mean 0.063, max 0.648 mm (too coarse) |

All meshing for checks, measurement and preview now goes through `classic.mesh_shape` (smallest element 2 x the
deflection, several cores). The job then finishes (385 s here). That run's piece 1 still came out as 9,474 facets: its freeform faces
failed the write-and-read-back check, and the repair loop, which turns the offending region into facets, could not find one
to blame. The failing file (kept with `TOSTEP_DUMP_ROUNDTRIP=<path>`) held one invalid face of 0.01 mm²: a needle 6.9 mm long and
0.005 mm wide lying on the cut plane, its edges' tolerances (0.037 and 0.045 mm, raised by sewing) wider than the face itself.
Every triangle near it belonged to the cut cap (a plane) or to facets, so no region of fitted surface could be demoted.
`ShapeFix_Shape` and `ShapeFix_Face` did not heal it; removing the face and sewing the rest again at a quarter of the
tolerance did (volume changed 0.001 %, solid closed). That is now the repair loop's last step (`_heal_tiny_invalid`: invalid
faces under 5 x tolerance² in area, up to 20, solid and volume checked, up to 4 rounds, because removing one sliver can leave
the next invalid; the second round was needed on S99). Result: piece 1 4,102 faces (420 NURBS, 12 round, 234 facet regions;
before 9,474 facets), whole job **324 s, 4,426 faces (was 10,171), mean 0.023 mm, worst 0.206 mm**. A middle step tried first
(facets for the freeform areas only) made it worse (20,269 faces) and was dropped.

**On threads (the author's question: "can OpenCASCADE only run on one thread; would containers help?").** Most of what we use
in OpenCASCADE is single-threaded (reading and writing STEP, sewing, shape repair); the mesher, the geometry check and
Booleans can use several cores. Python runs our own fitting on one core per process. A container is a process with walls,
and each piece already runs in its own process with its own OpenCASCADE, so containers would add start-up time and memory, not
cores. What leaves cores idle is the job's shape: 2 pieces use at most 2 cores, and when one finishes first the other runs alone.
Ideas queued: pieces skip the work the stitch repeats; more pieces than cores, queued; fitting the patches of one piece in a
pool of processes.
