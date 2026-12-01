<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# A Douglas-Peucker section picker for Loft (0.11.5-wip, TODO C2) — optional

Loft draws a solid through a few cross-sections. Which heights it uses decides how close it gets. The existing
picker (`pick_heights`) samples the section **area** at 200 heights and keeps the corners of that curve, up to
"max slices" (15), as set by "sensitivity". The new one (`pick_heights_dp`, from Unslice) describes each sampled
section by its **size (√area) and centre (u, v)**, all in mm, and runs Douglas-Peucker against height, greediest
split first: a section is added wherever a straight run between two picks would miss a sample by more than 0.02 mm,
up to 24 sections. A straight-sided stretch (a cone, a prism) needs only its two ends; a dome or a fillet gets
sections where it bends; a part whose centre wanders (a bent handle) gets sections for that too, which area alone
cannot see.

Option: **Section picker** (`loft_picker = area | shape`, `--loft-picker`), loft mode only, **default `area` (as
before)**. Code: `profile2d.section_curve`, `_dp_pick`, `pick_heights_dp`; tests `tests/test_loft_picker.py` (6).

## Measured (TODO: "test first on the knob, vase and filleted block"; `c2_bench.py`)

Knob = the golden `knob_plain.stl`. Vase = a turned profile (foot, belly, neck, lip), 64 segments. Filleted block =
40 × 30 × 20 mm, top edges filleted r 5, tessellated as a CAD exporter does. Cone = r 15, h 30.

| Part | Picker | Sections | Faces | Mean distance (mm) | Max (mm) | Volume |
|---|---|---|---|---|---|---|
| knob | area | 8 | 9 | 0.166 | 0.854 | −2.97 % |
| | **shape** | 24 (cap) | 25 | **0.048** | 0.380 | **−0.63 %** |
| vase | area | 9 | 10 | 0.211 | 0.663 | −2.67 % |
| | **shape** | 24 (cap) | 25 | **0.071** | 0.606 | **−1.08 %** |
| filleted block | area | 5 | 18 | 0.096 | 0.230 | −2.01 % |
| | **shape** | 20 | **78** | 0.076 | 0.200 | −1.63 % |
| cone | area | 5 | 18 | 0.105 | 0.340 | −2.83 % |
| | **shape** | **2** | **6** | 0.108 | 0.340 | −3.00 % |

All solids closed and valid; picking takes 0.15–0.24 s either way.

**Reading it.** The maximum distance is mostly set by both pickers starting and ending 1 % inside the part (so the
ends are cut short; this is why the cone is −3 % either way): the mean is the fairer comparison. Shape is closer on
every curved part (mean about 3× smaller on the knob and the vase), and half the sections on a straight part. The
cost is faces: the knob and vase hit the 24 cap, and the filleted block's rounded-rectangle sections give 78 faces.
That is why it is an option and not the new default: it changes the output, and whether more faces are worth it is
the user's call.

## Honesty ledger

* Four parts. The vase and the filleted block are rebuilt synthetic versions, not the research bench's own files
  (those were not in the repository).
* The 1 % end inset is unchanged and dominates the maximum distance; trying the ends at the true ends is a separate
  change.
* With the cap reached, the 0.02 mm promise does not hold (the knob and vase still miss by more somewhere).
* Max slices and sensitivity are ignored by the shape picker.
