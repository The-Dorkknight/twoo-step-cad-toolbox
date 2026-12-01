<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Volume guard and strict outlines (0.11.7-wip, 1 December 2026)

Two lessons from Unslice (its builds 0.2.2 to 0.2.4-wip, written up on 30 November in the "Unslice lessons for
STL to STEP" page) turned into toolbox options. The brief: safe, clean, cheap, and an option.

## What was already there (checked before building)

| Unslice lesson | In the toolbox already |
|---|---|
| Check the volume after every join | Slab route: each slab against its section before the fuse, and the fused solid against the mesh (1 %) before it is kept. Classic sliver repair: within 0.01 %. **Not** at the end of a normal conversion: the volume was printed and never acted on. |
| Lofts: match the wires up, ruled fallback | `CheckCompatibility(True)` and ruled lofts in `profile2d` since earlier versions. |
| Check closed as the STL is read back | Free edges counted and the STEP re-read before it is accepted. |
| Known-shape tests | Golden gate (box, sphere, cylinders, knob), but **no cone**. |
| Smooth outlines round off corners | Each fitted piece is checked, but not the finished outline: **missing**. |

So two things were built, plus the cone.

## 1. Volume guard (`volume_guard`: warn / fallback / off; default warn)

**What it checks.** After a surface conversion of a closed mesh (Classic, Standard, Quick and the routes inside
them), the solid's *signed* volume against the mesh's.

**Why signed.** `_volume()` takes `abs()`, so a solid turned inside out (negative volume) looks fine. The guard
reports that on its own.

**Where the limit comes from (no magic percentage).** If every point of the STEP is within the tolerance `tol` of
the mesh, the two surfaces bound volumes that differ by at most about `tol × surface area`. The guard allows twice
that, plus 0.2 % for the chord sag of curved areas. So a part is judged at its own tolerance: a thin plate gets a
wide band in percent, a chunky block a narrow one. (Unslice used a fixed 2 %: too loose for a block, too tight for a
plate.)

**What it does.**
- **warn** (default): a line in the log, and a "Volume check" line under the result, but the STEP is kept. Default
  because a warning changes no geometry (the project rule: geometry changes are opt-in).
- **fallback**: writes the exact faceted solid instead. It is always right, though every triangle is a face. The
  toolbox already builds that solid as its last line of defence, so nothing new can fail.
- **off**: no check.

**Cost, measured.** 0.042 s on the overhang test (190 faces) and 0.007 s on a 320-face ball: one volume integral.

**Found on the first run.** A plain 96-section cone (radius 10, height 25) comes out **1.93 % light** from every
surface engine (Classic, Standard and Quick all take the lathe route: 11 faces, 10 of them NURBS, worst 0.235 mm off).
That is beyond the 1.87 % this part's tolerance allows, and the guard flags it. With `fallback`, the result is the
exact 97-face faceted cone, 0.0000 mm off. The cone bug itself is **not fixed** (TODO). Two golden cases record it:
`cone-guard` locks "the guard catches it", and `cone-observe` holds today's result so it cannot get worse unnoticed.

**No false alarms** on the overhang test (−0.005 %), the knob (+0.346 % against a 0.6 %+ band), a faceted ball, or any
golden case.

## 2. Strict outlines (`strict_outlines`, opt-in)

**The gap.** Smooth outlines are built piece by piece, and each piece is checked as it is fitted. But an arc's
check lets a chord's middle sit `max(tol, 5 % of the radius)` off. That is right for a coarse true circle and
wrong where a run hides a sharp corner. For a 6.6 mm radius that allows 0.33 mm, exactly the error Unslice measured
on embossed numerals.

**The check (`profile2d.wire_follows`).** On the finished wire, against the traced loop:

1. every traced point within `tol` of the wire (traced points lie on the real outline);
2. the middle of every traced chord within `tol` plus that chord's own sag. The sag is estimated as `L·θ/8` from the
   turn θ at its gentler end, since a circle's chord L with turn θ sags L²/8R = Lθ/8. A turn over 30° is a corner,
   which bends nothing: a straight side between two corners gets no sag allowance;
3. every wire sample within `tol` plus the loop's largest chord sag (no overshoot).

Curves are sampled with `GCPnts_QuasiUniformDeflection` at `tol/20`, and the distances are shapely queries.

**The first try was wrong, and it is worth saying why.** The first try used one sag figure for the whole loop: a
cubic spline through every traced point, the existing `_sag_allow`. On a loop with a kink that spline overshoots,
and the "sag" came out as 1.43 mm, so it would have let anything through. The per-chord estimate fixes that.
Sampling curves at a fixed 33 points was also wrong: the samples' own chords sagged 0.048 mm on a 10 mm circle, and
a true circle failed.

**Measured on 101 synthetic loops (tolerance 0.035 mm).**
- Kept as smooth, as they should be: true circles (96-gon and a coarse 24-gon), scalloped circles, and a dense "4"
  with noise.
- Rejected: 7 kinked letter-like loops, two arcs meeting at a 0.05–0.3 mm step. Their smooth fits strayed
  0.047–0.147 mm past the allowance.
- 3.1 s for all 101: about 30 ms a loop including the fit, the check itself a few ms.

**What it does when a loop fails.**
- In *extrude → smooth sketch*: that loop is kept as straight segments (the note says so).
- In the *slab route*: if a slab's volume misses its section, that slab is rebuilt with straight segments before the
  whole route is given up.

**Not shown on a real file yet.** On the meshes built for this, the existing slab check already kept or rejected the
same parts with and without the option. The option changes the outcome only where a smooth fit strays and the
part's own check would not catch it. Unslice's numerals were such a case; no toolbox test file is yet.

## Not done

- Volume checks around each sewing pass (Unslice checks every join). The final check catches the result. A
  per-pass check would also say *which* pass, but it needs the sewing loop opened up.
- The experimental Quad patches and v2 engines do not run the guard. The extrude/loft modes don't either, since an
  extruded silhouette is meant to differ from the mesh.
- The cone bug.
- Lesson 6 (sampling a fixed small distance inside an edge) does not apply: the toolbox has no such check.

## Honesty ledger

- All numbers are from the cloud Linux machine (2 cores), cadquery-ocp 8.0.1.1.0.
- The kinked loops are synthetic. Whether embossed text on a real print trips strict outlines in the toolbox
  (rather than in Unslice) is untested.
- The 2·tol·area + 0.2 % band is reasoned, not tuned on many parts: 11 golden cases plus 3 files.

## Appendix: OpenCASCADE fuse tricks that did not work (from Unslice, kept so nobody retries them)

Tried in Unslice 0.2.3-wip on the joins of a slab-and-loft stack that failed (one Cura print, OCP from this toolbox):

| Tried | Result |
|---|---|
| Plain sequential fuse | 2 solids, invalid |
| Fuzzy fuse, 1e-7 to 1e-3 | "valid", but the bottom 40 mm vanished |
| Glue modes (Shift, Full) | invalid, or up to 44 separate solids |
| ShapeFix after every join | crashed Python (segfault) |
| Overlap the pieces by 0.001–0.05 mm | lost material: 1,822 of 2,154 mm³ |
| One multi-argument fuse | 13 solids, worse fit |
| All straight-segment prisms | exact (0.004 mm) but 14 touching solids that would not merge |

What worked there was a volume check on every join, both ways, plus a loft that is undone and rebuilt when it spoils
the next join.
