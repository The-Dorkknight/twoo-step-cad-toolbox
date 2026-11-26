# Lofting the grip: slice, fit one smooth outline per slice, loft (24 November 2026, afternoon)

*Twoo STEP CAD Toolbox 0.11.4. The author's idea: "slice the object like a 3D printer, use the slices as sketches, loft the
sketches. Probably only any good where there are organics." This is the bench for it, run on the two real S99 pieces. Not
yet in the app: a research bench (`tools/loft_bench/`).*

![outline gap along the grip, and three slices](images/s99-loft-bench.jpg)

## 1. What the bench does
1. **Slice** the piece across its long axis every 0.25 mm (217 to 327 slices a piece; 1 second). A slice that is not one closed
   outline (a hole, a second island) is not part of any stretch.
2. **Describe each outline as a radius at 192 equal angles** about a slowly drifting centre, so every slice has the same
   shape of data and the start points line up by construction (no twist). Then **smooth along the length** (0.75 mm) and very
   lightly round the outline: this is where the scan's noise is averaged away.
3. **Check each smoothed outline against its own raw slice** (98th-percentile gap, both directions). Where the gap is under
   0.16 mm for 8 mm or more, that **stretch is a candidate**.
4. **Keep only the slices that matter**: the one worst predicted by its neighbours, until none is off by more than 0.03 mm,
   no two closer than 1.5 mm and no gap wider than 4 mm (a spline through unevenly spaced slices overshoots: the first try
   with gaps up to 8.5 mm gave a solid of 15,000 mm³ for a part of 8,200).
5. **Loft** them (OpenCASCADE `ThruSections`, smooth, not ruled; closed periodic splines through the points), caps at the ends.
6. **Measure** the result against 120,000 random points of the raw scan inside the stretch.

## 2. Results (S99, the two halves of the 2-piece cut; 2 cores)
| piece | stretches found (mm along the piece) | faces now (current pipeline, same stretch) | faces by loft | mesh to loft: mean / 99th / worst (mm) | time |
|---|---|---|---|---|---|
| tip + grip (piece 2) | 1.0 to 17.0, **29.2 to 56.0** | 26 and **187** | 3 + 3 (incl. caps) | **0.027** / 0.112 / 0.195 | 5.7 s |
| nose + collar (piece 1) | 7.8 to 20.5, 22.0 to 35.0, 59.5 to 82.5 | 3, 3, 4 | 9 (3 each) | 0.020 / 0.053 / 0.148 | 7.5 s |

* The current pipeline's whole-piece figure for comparison: mean 0.022, worst 0.158 mm over the whole piece (250 s).
* **The waisted, non-round grip (piece 2, 29 to 56 mm) is where it pays: 187 faces become 3**, at the same deviation to the
  scan (mean 0.03 mm, the scan's own noise). The round and near-round stretches (piece 1, the cylinder-like parts) were
  already 3 to 4 faces each from the lathe and extrusion steps: **no gain there, and no harm**.
* **It refuses what it cannot do.** Between 17 and 29 mm the outline grows a notch with straight walls (a pocket for a button):
  not star-shaped, gap up to 0.8 mm, so that stretch is left to the ordinary patches. The collar at 56 to 77 mm is a step and
  an island; also left alone.
* Mistakes the bench made on the way (kept, because they are what the real build has to avoid): resampling by arc length let
  the start point jitter, so the loft needed 61 slices and still measured 0.26 mm off; sampling the loft with a coarse grid
  made a 0.03 mm surface look 0.4 mm off; a fixed centre made the angled slices look wrong. A 1 mm angular smooth rounded the
  corners of the flat side (0.5 mm worst): 0.6 of a sample at 192 samples keeps them (0.15 mm).

## 3. How it would go in the app (not built)
Use the machinery slicing already has. Where a stretch is found, **cut the mesh at its two end planes** (the pins and cap
removal of `splitrun.py` do this), convert the remaining pieces as now, and **drop the lofted solid in between** with the
same sew / flat-filler / fuse stitch. Two gains: faces (the grip's 187 become 3) and time (pieces to convert shrink: for piece 2
the middle 43 of 77 mm would no longer be fitted, roughly 40 % of a 250 s job). Checks that must stay: a stretch is only taken
if the 3D deviation is inside the same allowance as every other face; otherwise the patches stay. Matching the end outline
of a loft to its neighbour's edge is the open question (the neighbour is fitted to the cut plane's pinned points, so it should
meet within the sewing tolerance, as the existing cuts do).

## 4. Limits and what was not tested
* Needs an outline that goes round the centre once (star-shaped to a small margin); a deep re-entrant notch is not.
* One part (S99), two pieces; the stretch's end positions follow the slice step (0.25 mm).
* Seam lines (the grip's parting lines, FACET_CLEANUP.md section 5) are not yet used as the loft's edges: the loft is one smooth
  face all the way round, so the parting line is not a loft edge, only a 0.02 to 0.1 mm feature smoothed into it.
* Never run on CAD meshes (a lofted stretch of an exact cylinder would be a worse answer than the cylinder: the bench would have
  to refuse stretches the lathe / extrusion steps already claim).
* 0.05 mm slices were not used: the bench slices at 0.25 mm to measure, keeps 8 to 13 of 65 to 108 slices per stretch.
