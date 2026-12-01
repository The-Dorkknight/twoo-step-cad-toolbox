# Outstanding fixes and tweaks, researched and ranked (1 December 2026)

Every open TODO item was read against the code, and the ones a measurement could settle were measured (Linux, 2 cores, one
process per run: `tools/cad_features.py` makes the parts, `tools/guard_matrix.py` runs them). The parts are CAD-style: one
band of long triangles per surface, the way CAD programs export STL.

## The new measurements
| Part (96 sections) | Classic | Ladder (Quick) | Staged | What a CAD user expects |
|---|---|---|---|---|
| countersunk hole in a plate | **103 faces** (the 90° countersink is 96 flat strips) | 103 | 103 | ~8 faces |
| cylinder with 1 mm 45° chamfers | 7 faces, but the chamfers are **4 spheres** | same | same | 2 flats, 1 cylinder, 2 cones |
| true cone | 11 faces, 10 NURBS, 1.93 % light, 0.235 mm off | same | same | 1 flat + 1 cone |
| frustum (cone, tip cut off) | **98 faces** (96 flat triangles) | 98 | — | 2 flats + 1 cone |
| torus | 56 NURBS faces, 29 s | **9 exact faces, 6 s** | 9 exact, 7 s | a few torus faces |
| rounded-corner box, hex nut | 10 / 9 exact faces | same | same | same: fine |

Worst point divided by the tolerance, for the deviation-warning candidate: chamfered cylinder 1.0, countersink 0.1, rounded
box 0.2, hex nut 0.2, torus 1.8 (Classic) / 0.5 (Ladder). With the earlier runs that makes **13 parts with no false alarm
at 5 ×**, and two real catches (cone 12 ×, Staged knob 16 ×).

## Why cones fail: three causes, found by tracing `rough.py`
Classic can already **build** an exact cone (the roughing stage writes `Geom_ConicalSurface` through `rough.RevSurf`). What
fails is **finding** one on a coarse mesh:
1. **The lathe profile is fitted to mesh corners only** (`_fit_profile`). A CAD cone or chamfer has corners at just 2–3
   heights, so after binning there are fewer than 6 profile points and the fit returns nothing. Adding the cut-line points
   (which lie on the surface) as data fixed this part: the chamfered cylinder then got 2 × 192 triangles claimed as
   lathe shapes (a scratch prototype, not in the code).
2. **The axis estimate degenerates on one band of triangles.** On a cone side alone every triangle centre sits at the
   same height, so every normal line passes through one point on the axis, and any line through that point fits. The
   finder picked a **horizontal** axis for an upright cone.
3. **The meridian cut returns nothing** on a one-band frustum.

(1) is a 3-line fix; (2) and (3) are the real problem, and they are the same problem the cylinder witness solved for
cylinders in 0.11.5: a section across the part is a ring of points on one circle, whatever the facet layout.

## Ranked list
Ranked by value to a real CAD user against cost (code and the user's computer). "Cheap" in Matthew's sense.

| # | Fix | Value | Cost | Risk | Needs Matthew? |
|---|---|---|---|---|---|
| 1 | **Cone witness**: circles at 3 section heights along each axis, same centre, radius linear in height → a cone. Facets on it handed over as a known lathe shape (the `known_swept` hook Guesstimate already uses), so the existing roughing builder writes a true cone. Frustums, chamfers and countersinks first; a cone reaching its tip second (its tip triangles touch the axis, which the builder avoids today). | High: countersinks and chamfers are on most machined parts. 103 → ~8 faces; spheres → cones; cone 1.9 % light → exact | ~150 lines, about +0.05 s per part (sections are already cut for the cylinder witness) | Medium: must not steal a fillet that blends into a flat (the cylinder witness's knob lesson: check the ends are sharp) | No (golden cases from `cad_features.py`) |
| 2 | **Volume guard in Quad patches and v2** | Medium: those engines report volume but never check it | ~20 lines; both already compute the STEP volume | Low | No |
| 3 | **Warn when the worst point is over 5 × the tolerance** | Medium: catches what the volume guard misses (local errors) | ~10 lines; the number already exists | Low: warn only, 13 parts, no false alarm | No |
| 4 | **Profile from corners plus cut points** (cause 1 above) | Low on its own, helps #1 on denser meshes | 3 lines | Low; golden gate decides | No |
| 5 | **Torus on Classic**: 56 NURBS in 29 s; Ladder gives 9 exact faces in 6 s. Classic is still the `engine` default in the manifest (the app's Standard preset is `auto`). Either point people at Standard, or run the lathe roughing in Classic when the ladder signals say "lathe" | Medium for turned parts | none (docs) or ~20 lines | Low/medium | Decide: keep Classic as the plain default? |
| 6 | Loft ends at the true ends, not 1 % inside | Low-medium (sets the max distance on every loft) | small | Low | No |
| 7 | Join a witnessed cylinder to a tangent round (knob) | Medium | large | High (the 69 → 1,021 faces trap) | No |
| 8 | Unslice README: point at the Install tab installer | Docs | minutes | none | No |
| 9 | Grid-like (voxel) mesh detection; ragged-rim denoise; round clean vents | Medium for scans | medium–large | Medium | Real scans help |
| 10 | Slab route and witness on **real CAD STLs**; S99 and the 7th-gen i3 run; add-on installer on Windows/macOS; why Unslice's launcher showed no tab | Proof, not features | — | — | **Yes**: files and machines only Matthew has |

## Recommendation
Build #1 to #4 together as one release (they share the golden cases and touch the end of the converter). #1 is the only
one with real value and real risk; the rest are small and safe. Then decide #5. Items in #10 need Matthew's files or
machines; nothing here can replace them.

## Not done here
No code was changed for these findings (only the two tools). The prototype for cause 1 was a scratch file. Only Linux.
