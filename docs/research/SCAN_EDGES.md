<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Straightening the straight triangles: edge-keeping smoothing, a better "is it a scan?" test, and what it did to clean CAD (research note, 19 November 2026)

**Asked because** the real S99 scan converted in 15 minutes (Moderate, Standard) but came out as 6 flat faces, 5 round
faces, 472 freeform patches and 610 facet regions, worst point 2.09 mm. Then, from the author: *"assuming everything is a
scan and straightening already straight triangles could cause [trouble]: please run the ghost and box benchmarks to see,
apply anything useful learned; perhaps a dialog that something looks like a 3D scan, accept / reject and go Classic."*
All times: the 2-core Linux test machine, Standard preset, Moderate profile, unless it says otherwise.

## 1. Why a scan came out as hundreds of patches
The patch layout splits every smooth area until each patch is a disk that bends less than 60 degrees. On the iron
stand-in (150,000 triangles after reduction) it made **1,514 freeform patches, median 15 triangles each**, and the
reasons were: bend too wide 1,290 times, not a disk 23 times. Noise is why: 0.04 mm of noise on 0.5 mm triangles tilts
neighbours by about **10 degrees** (median 9.8), 11 % of the edges look sharper than the 30-degree crease, and every
one of those cuts the surface. The same thing is what makes the scan slow and the result facets.

## 2. Smoothing that keeps edges (`edgesmooth.py`)
Bilateral normal filtering (Zheng et al. 2011) and the vertex update (Sun et al. 2007), in NumPy/SciPy, no new
dependency: each triangle's direction is averaged only with neighbours that already point nearly the same way, then the
points are moved to agree. Tried on the 150,000-triangle iron stand-in against the noise-free shape it was made from:

| Setting | neighbouring triangles apart (median) | mean distance to the true shape | time |
|---|---|---|---|
| as fitted (no smoothing) | 9.8° | 0.0131 mm | |
| **σ 0.25, 5 passes (chosen)** | **1.1°** | **0.0067 mm** | 2.4 s |
| σ 0.35, 20 passes | 1.4° | 0.0157 mm | 4.4 s |
| σ 0.50, 10 passes | 1.8° | 0.0266 mm | 3.1 s |

Stronger settings smooth more and move the surface *away* from the truth, so the gentle one is the default. Two
additions came from the benchmarks:

* **Pinned points.** On a clean dense box the smoothing moved a corner by **2.4 tolerances**. Points where the filtered
  directions still differ by more than 40 degrees (real edges and corners) are now never moved: the box's largest move
  is **0.10 tolerance**, and the scan is still smoothed (0.0080 mm to the truth against 0.0067 unpinned). Pinning on the
  *unfiltered* directions did not work: noise alone pinned a tenth of a scan's points and the result stayed rough
  (median 2.0°).
* **A turned-over triangle is a fold:** its points are put back.

## 3. "Is it a scan?" (`scandetect.py`)
0.11.3 asked how far three Taubin passes move the points (median over a tenth of the tolerance). That called **two clean
organic meshes scans** (a marching-cubes ghost and the iron's noise-free twin), because any smoothing pass shrinks a
curved surface a little. The measure that separates them is the typical angle between neighbouring triangles, ignoring
real creases (30° and up):

| Mesh | triangles | typical angle |
|---|---|---|
| clean box (subdivided) | 786,000 | 0.00° |
| clean cylinder | 524,000 | 0.00° |
| clean ghost, marching cubes | 313,000 | 0.09° |
| clean iron stand-in (truth) | 634,000 – 651,000 | 0.00 – 0.06° |
| rounded box, marching cubes | 59,000 | 0.00° (p90 2.9°) |
| **iron stand-in scan, 0.04 mm noise** | 649,000 | **13.1°** |
| **organic stand-in scan** | 635,000 | **13.2°** |
| **the 653,000-triangle S99-like scan** | 653,000 | **13.3°** |

Over 100,000 triangles and 2° or more is a scan (or: over 100,000 and the clean-up had to remove loose pieces or fill
holes). Nothing clean came within a factor of 20. *Not measured:* a real scan with much less noise, and the real S99
file, which is why the page asks.

## 4. The dialog
Before a conversion of a file over 4 MB the page asks the server (`/api/scancheck`, a few seconds at 650,000
triangles). If it looks like a scan: **"Yes, treat it as a scan"** (the scan rules), **"No, it's CAD: use Classic"**
(`scan_mode = cad`, engine Classic), or Cancel. *Advanced → Is it a 3D scan?* sets the same thing for good
(`--scan-mode auto|scan|cad` on the command line). Clean CAD and small files are never asked about.

## 5. What the benchmarks found (and fixed)
* **A crash that had nothing to do with scans.** The golden gate's `stepped` case (two small boxes, 12 triangles each)
  failed with `IndexError`: the 0.11.2 clean-up threw away every piece with under 20 triangles as a "speck", both boxes
  included. A piece is a speck now only if it is tiny in area, or a handful of triangles **and** under 2 % of the
  biggest; if nothing is kept the biggest stays. All nine golden cases pass.
* **A plain reduction of every dense mesh cost a clean box five faces.** The 786,000-triangle box converted in 38 s to
  6 faces on 0.11.1; the 0.11.3 pre-reduction made it 15 s and **11 faces** (4 NURBS, 1 facet). The reduction now runs
  for scans only; the box is back to 6 faces, 38 s.
* **A reload.** The Standard preset looks at a part with the quad-patch engine and then hands it to Ladder, and both
  loaded and prepared the same file (about 15 s twice on the stand-in). The prepared mesh is kept for the second call
  (same file, same settings, a copy).
* **Organic scans are better left as they were.** The bent organic stand-in scan took **307 s, 8,487 faces** on 0.11.3.
  With the smoothing and the scan route it took **over 18 minutes and the run did not finish** (46,516 faces; the
  process was gone after "measuring the result"). The smoothing makes the router call it a turned part (lathe 54 %)
  and that route claims 37 swept faces, 19 of them wrong. So a scan whose route is **not** lathe or prismatic goes back
  to the mesh as it was before the smoothing, and the 0.11.3 route: **339 s, 8,239 faces, worst point 0.244 mm**
  (0.267 on 0.11.3).

## 6. Where it stands on the soldering-iron stand-in
Same part, Standard, Moderate:

| Build | Time | Faces | Facets (area) | Worst point |
|---|---|---|---|---|
| 0.11.3, run alone | 23.5 min, then every curved area written as facets | 78,547 | all curved | 0.058 mm |
| this build, scan route without the second reduction | 6.1 min | 7,099 | 5.1 % | 0.073 mm |
| this build, crease forced to 30° | 8.8 min | 28,082 | | 0.132 mm |
| this build, a variant that reduced the smoothed mesh again | 16 min | 18,750 | | 0.041 mm |
| this build, final code (the rules of section 5) | **did not finish in 37 minutes**: stuck in the first round's "which faces cannot be drawn" test, one OpenCascade meshing call over the whole shape at 0.2 × tolerance (`_faces_not_drawn`, found with py-spy) | | | |

The spread (6 to 16 minutes) is the write-and-read-back repair loop, which is still 40 to 75 % of the run and still not
bounded (the one attempt to cap it hung, SLOW_SCAN_2.md). The face counts and facet areas are what moved.

One run of four hung where the others took 6 to 16 minutes, and it hung in the same kind of place as the capped-rounds
experiment of SLOW_SCAN_2.md: a whole-shape OpenCascade meshing call with no time limit. **The scan route is faster on
average and its face count is far better, but it is not safe from that hang, and neither is 0.11.3.** The real S99 scan
on 0.11.3 finished (15 minutes).

## 7. The real S99 file (20 November 2026)
The author's own run of 0.11.4-wip on the real scan (161 × 21 × 14.6 mm, 620,944 triangles, closed, 1.2° between
neighbouring triangles after loading) came back in 7 min 22 s, *faster than 0.11.3's 14 min 51 s*, but with a section of
the iron and a cylinder wall "missing" and a reported 0.33 mm mean and 5.19 mm worst. With the STEP and the STL in hand:

| | what the app said | what it is |
|---|---|---|
| surface area of the STEP | (drawn: 4,863 mm²) | **6,288 mm²** (the scan: 6,298) |
| volume | -0.067 % | -0.07 %: nothing is missing |
| mean / 99th percentile / worst deviation | 0.328 / n.a. / 5.19 mm | **0.026 / 0.13 / 0.29 mm** (3 of 30,000 points over 0.3) |

Three swept faces (1,568 mm², a quarter of the surface) were not drawn by OpenCASCADE's mesher (one never, at any setting),
so the preview had holes where they are and the deviation check measured against the holes. **The result was good; the picture
and the number were wrong.** Fixed by drawing a short face from its own surface (paper D31). Other findings: the edge-keeping
smoothing did nothing for this scan (it is not noisy enough, and the route was *mixed*, so it was put back as it was); the
speed-up came from the 0.3 mm "guesstimate" stage (150,000 → 33,162 triangles, 76 s), not from the smoothing; and a run here (2
busy cores) took 20.5 minutes, 14:38 of it in the write-and-read-back check. The log of that run was not saved before this
version, which is why 0.11.4 now saves every job's log beside the result.

## 7a. Is S99 a broken scan, and did it change how CAD meshes are treated? (20 November 2026)
Asked by the author: *"wouldn't want to be training everything on one broken scan ... my fear is applying assumptions from a
broken scan to CAD STL."*

**S99 is not broken.** Measured on the file: one closed, consistently wound mesh of 620,944 triangles (two bodies, one a
speck of 12 triangles), no degenerate triangles, 26 tiny ones; median edge 0.147 mm; triangle quality median 0.85 (1 is
equilateral), 0.7 % below 0.3; a point sits typically 0.0015 mm off the plane of its neighbours (99 % within 0.008 mm);
neighbouring triangles typically 1.17 degrees apart, 0.14 % of them over 30 (the real edges). That is a **finished scanner
export** (meshed, smoothed and closed by the scanner's software), at the clean end of what scans look like, not raw scanner
noise. Its quirks are the usual ones: far from the origin, a thin tip and neck.

**Nothing in the automatic path was tuned on it.** The "is it a scan?" test (D29) draws its line at 2 degrees of random tilt
from the stand-in scans (13 degrees) against clean meshes (0.00 to 0.09 degrees). **S99 measures 1.17 degrees, so the automatic
test calls it not a scan**: every scan rule ran on it only because the author answered "yes, it's a scan". A clean CAD STL
answered "auto" or "it's CAD" gets none of them: no denoise, no plain reduction, no edge-keeping smoothing, no guesstimate. What
S99 did change (D31, faces the mesher would not draw; the slicing fixes) is about drawing and joining faces, and applies to
every mesh for the better.

**What guards CAD:** the golden gate (box, stepped block, sphere, cylinder in three engines, knob in three forms: all inside
their limits after every change today); the dense 786,000-triangle box (6 faces, the regression found and fixed in 0.11.4);
and, new, slicing on clean CAD: a 376,832-triangle box sliced gives the same 6 faces and zero deviation as whole, and a
539,874-triangle cylinder 3 faces as whole (the cut's two halves merged back), with no scan step in either log.

**What slicing did get wrong on CAD, found by this check and fixed:** a coarse cylinder (128 facets around) sliced with the
Classic engine came out as 75 faces against 3 whole. The cut adds many short edges along each piece's rim (1,152 points on the
cut against 385 on the cylinder's own end) and Classic's flat-face test counts border edges, so each facet row looked half sharp
and was kept as a flat face. Pieces of a CAD mesh now use the border-length rule (`plane_rule = length`, an option Classic
already had): exact surfaces only again. On that coarse cylinder the round face can stay in two halves at the cut (the merge
does not join them there; on the dense cylinder it does): a seam, not a wrong shape. Tests: `tests/test_slice.py::Cad`.

**And a third, found when the bench was made repeatable.** The bench drew its measuring points at random, so its worst point moved
(0.214 to 0.242 mm on the same code); seeded, the coarse CAD bar measured 0.239 mm sliced against 0.186 mm whole in its clean
bands, away from every cut. Each piece judged sizes against itself: the sharp-edge angle came out 10 to 12 degrees in the pieces
against 11 whole, and the size-relative rules of the flat-face search (narrow-strip width, small-face area) were half as strict,
so the pieces found 2 of the 15 round boss walls the whole part found. Pieces of a CAD mesh now measure against the whole part
(`TOSTEP_REF_DIAG`, `TOSTEP_REF_AREA`) and Classic pieces use the whole part's sharp-edge angle: **sliced 0.159 mm worst, 0.0018 mm
mean, against whole 0.186 and 0.0028**.

## 7b. Lathe shapes on a real scan: one axis per section (23 November 2026)
The sliced S99 looked "porridge-y even around areas I would expect lathe to make clean rounds". Measured on the tip-end piece
(x from -91 to -7 mm): one axis fitted to the whole piece lines up with the grip, which is out of round by up to 0.19 mm about
its own best circle (radius 6.88 mm, residual std 0.06 mm, the real part or the scan). The thin shaft and tip are round to
0.012 to 0.019 mm (worst 0.056) about *their own* centres, but those centres drift 0.1 to 0.14 mm from the grip's axis, so the
lathe fit claimed 4 % of the piece. The traced profile was also short: no single cut ran the whole length (longest 40 of 84 mm).
Fix (`rough._axis_sections`): when one axis claims less than half, cut the area across its axis where the median radius jumps by
more than 3 x tolerance or 5 %, and fit each section with its own axis and profile. Result on that piece: 6 lathe faces, 29 %
of it (most of the rest is the grip); in the full sliced run that piece became 67 % exact swept faces at 0.011 mm mean
deviation. The golden gate is unchanged (all 9 inside their limits). The route of each piece now follows the whole part's.

![S99 tip end before and after](images/s99-lathe-sections.jpg)

## 8. Not done
* **Bound the drawability test.** Give `_faces_not_drawn` the same runaway protection `shape_to_mesh` has (a minimum
  edge size when edges carry a large tolerance), or mesh in a child process that can be stopped. Not tried: the hang is
  one run in four and each run is 15 to 35 minutes.
* The write-and-read-back loop. A cheaper first test for the faces that cannot be drawn.
* A real scan with little noise, and the real S99 file with this build.
* Whether a mixed scan (flats and rounds) would do better with the smoothing if only its turned parts were claimed.

Scripts: `docs/research/scripts/scan_edges/`.
