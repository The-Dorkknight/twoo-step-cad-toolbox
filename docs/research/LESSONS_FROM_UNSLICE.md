<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# What building Unslice taught us about STL → STEP (research note, 29 November 2026)

**WORK IN PROGRESS** · for Twoo STEP CAD Toolbox `docs/research/` · measured on a 2-core cloud Linux machine,
not on a 7th-gen i3 · every test mesh is synthetic.

Unslice (the G-code → STL + STEP plug-in) had to solve three toolbox problems from the other side: build a STEP
from stacked sections, reduce a dense mesh without opening it, and stay inside 2 GB. This note lists what carries
back to the toolbox's own STL → STEP path, cheapest first ("cheap" = light for the user's computer, or little code).
Nothing here has been built into the toolbox yet.

## Summary

| # | Change | Where in the toolbox | Cheap for the user | Cheap to program | Evidence |
|---|---|---|---|---|---|
| 1 | After pyfqmr: no `process=True` merge; drop doubled faces; join vertices only where float32 makes them one; check closedness with plain NumPy | `classic.plain_reduce`, `classic.reduce_within`, `v2` | Yes: reductions that are thrown away today are kept, so later steps work on fewer triangles | ~40 lines (exists in Unslice `rebuild.py`) | 6/6 noisy reductions stayed closed against 3/6 today; one case where `plain_reduce` gives up even after surgery |
| 2 | **Slab route** for prismatic parts: section at every flat level, extrude runs of identical sections (holes as inner loops), fuse, check deviation | a new rung before patch fitting (Ladder / Standard) | Yes: 2 s and 7–15 faces against 5–6 s and 87–95 faces | Unslice's `slabs.py` + `slabstep.py` (~400 lines), input from `mesh.section` instead of G-code | Two parts below; holes come out as true cylinders |
| 3 | Section picker by Douglas-Peucker on √area and centre (instead of the area curve) | `profile2d.pick_heights` (Loft) | Yes: a straight-sided run needs 2 sections | ~30 lines | A cone: 2 sections, volume −0.09 % from the true cone; knob not yet tried |
| 4 | Closed check, volume and STL writing in NumPy, not via a second `trimesh.Trimesh` of a huge mesh | everywhere a big scan is checked or saved | Yes: memory | small | In Unslice: 6.2 GB → 2.0 GB peak on a 7.7 M → 3.2 M triangle surface |
| 5 | Call a mesh "closed" only after an STL round trip (float32 positions joined) | anything that writes an STL (hardpoint STL, labelled saves) | Avoids handing out STLs that reopen as hundreds of pieces | ~25 lines | Unslice's T-part: closed in memory, 3,720 pieces when read back, before the fix |
| 6 | Cylinder witness from sections (`profile2d._round_fit` on section loops) | Classic's primitive search | Fewer NURBS faces on plain holes | small | Classic wrote a 64-segment through-hole as 35 B-spline faces; the section fit found the circle at once |
| 7 | A log line before every silent native step ("silent until it ends, about N s") | pyfqmr calls, sewing, unify | Users see it is alive | trivial | Unslice's thinning of 3.2 M triangles was silent for ~55 s before the line was added |

## 1. Mesh reduction that stays closed

pyfqmr is used in several places followed by `trimesh.Trimesh(..., process=True)`, and the result is kept only if it
is still watertight. On clean CAD meshes that is fine (icosphere, torus, capsule, annulus, cone at 50 %, 25 % and
10 %: all closed either way). On dense, rough meshes, the kind scans and voxel-style meshes produce, the merge
inside `process=True` joins vertices pyfqmr left close together and the surface opens:

| Mesh | Triangles → target | `process=True` closed | no merge + drop doubled faces + float32 join | toolbox `plain_reduce` |
|---|---|---|---|---|
| noisy sphere (scan-like, 0.03 mm noise) | 81,920 → 20,480 | **no** | yes | kept (after its repair) |
| noisy sphere | 81,920 → 4,096 | yes | yes | kept |
| cone, marching-tetrahedra mesh | 298,516 → 74,629 | **no** | yes | **gave up** |
| cone | 298,516 → 14,925 | yes | yes | kept |
| T-part, marching-tetrahedra mesh | 214,472 → 53,618 | **no** | yes | kept (after its repair) |
| T-part | 214,472 → 10,723 | **no** | yes | kept (after its repair) |

What pyfqmr actually leaves behind on these meshes: some faces twice (a collapsed sliver) and occasionally two
vertices on one spot. Removing both copies of a doubled face and joining vertices only where single precision makes
them one spot fixes all six, with no cutting and hole filling. `reduce_within` (Guesstimate) has no repair step,
so today it stops at the first reduction that opens and keeps the denser mesh: everything after it is slower. The
fix costs one `np.unique` and one sort per try.

## 2. The slab route on STLs: the research's rank 1, now shown working with holes

`docs/research/SLICER.md` ranked "sections at every flat level, extrude slabs whose ends agree, holes as inner
loops" first, and reported that every slice variant failed on parts with holes (the loft takes one wire). Unslice
never lofts a constant slab; it extrudes it, so holes are inner loops of one face. The same code was fed sections
of two STLs (exported the way CAD exports: 64- and 48-segment holes) at every distinct vertex height:

| Part | Slab route | Toolbox Classic (default) |
|---|---|---|
| block 30 x 20 x 10 with an 8 mm hole | 1 slab, **7 faces (6 planes, 1 cylinder)**, 5,497.38 mm³, max 0.002 mm from the mesh, 2.4 s | 87 faces (52 planes, 35 NURBS), 5,497.56 mm³, max 0.015 mm, 4.9 s |
| stepped bracket, three holes | 2 slabs, **15 faces (12 planes, 3 cylinders)**, 13,539.29 mm³ (true 13,539.2), 2.0 s | 95 faces (63 planes, 2 cylinders, 30 NURBS), 13,540.40 mm³, 5.9 s |

The bracket test mesh was two touching bodies concatenated (no boolean library in the sandbox), so its
mesh-deviation figure is not valid (3.7 mm: points on the hidden inner face); volume and face counts are.

To make it a toolbox rung: pick the axis (Z, then the other two, or the axis with the most horizontal-face area),
take sections half-way between consecutive distinct vertex heights, group identical neighbours, extrude, fuse,
unify, and accept only within the usual deviation check, otherwise fall through to the existing engines. It costs
milliseconds for the sections and a second or two of OpenCASCADE. Not tried: parts that are prismatic along a
tilted axis, several axes at once, nearly-flat but not exactly flat levels, real exported parts.

## 3. A cheap section picker for Loft

`pick_heights` simplifies the area curve; the research found Loft at 0.854 mm on the knob with 8 sections and asked
for a curvature picker. Unslice picks sections by Douglas-Peucker in height on (√area, centre x, centre y) with a
0.02 mm tolerance and caps a loft at 24 sections (the kernel fails past ~160). A straight cone needs 2; a dome or
fillet gets more where it bends. Measured only on the cone. **Next test: the knob, the vase and the filleted block
from the research bench.**

## 4–7. Smaller items

* **Memory.** Unslice's first version needed 6.2 GB for a 120 x 80 x 40 mm part (killed); most of it was `trimesh`
  objects built only to ask "is it closed?" and to write the STL. A NumPy closed check (every edge used twice, once
  each way, on float32-joined positions), a NumPy volume and a direct binary STL writer brought the peak to 2.0 GB
  for the whole process. Worth doing on the toolbox's scan path (Potato profile).
* **Closed means closed as an STL.** An STL keeps positions only, so two distinct vertices on one spot pinch when
  the file is read back. The toolbox writes STLs (hardpoint STL, `--save-labelled`): check them by the same rule.
* **Cylinder witness.** The research's rank 5 ("a few sections as a density-independent witness") would have caught
  the hole that Classic wrote as 35 NURBS faces: `_round_fit` on a section loop recognises it immediately.
* **Silent native steps.** pyfqmr and OpenCASCADE give no progress; one line before each with a time estimate (from
  triangle count) is enough for "is it alive?".

## Also seen

* The toolbox's fitter does badly on meshes made by marching cubes/tetrahedra (Unslice's block: 25,400 slivers
  cleaned, faceted fallback after 181 s; its cone: 522 curved pieces). If the toolbox ever accepts voxel-remeshed or
  scanner-software meshes, it should detect grid-like meshes and remesh or reduce them before fitting.
* A **hardpoint STL** written by Unslice (faces known from the G-code) would hand the surface fitter the faces it
  now guesses; noted in Unslice's `docs/RESEARCH.md` §10, not built.

## Honesty ledger

Synthetic meshes only; one run each; 2-core cloud Xeon; no i3, Windows or macOS. The slab-route STLs were made
with `trimesh.creation.extrude_polygon`, not exported from a CAD program. The reduction table uses pyfqmr
aggressiveness 5 with `preserve_border=True`, as the toolbox does. Nothing was changed in the toolbox.
