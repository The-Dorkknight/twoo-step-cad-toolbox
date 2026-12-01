# Where the volume guard and strict outlines sit in the ladder, and whether they pay (1 December 2026)

Tested on Linux, 2 cores, one process per run (`tools/guard_matrix.py`). Parts: the real `overhang_test.3mf` (7,436
triangles, numerals and overhangs), the knob (`tests/data/knob_plain.stl`), and made parts: box, stepped block, 96-section
cylinder, sphere, 96-section cone, two frustums. Engines: Classic, Staged, Ladder (Quick/Standard are the same code with
other settings). Settings: guard warn / off / fallback, strict outlines off / on.

## 1. Cost and false alarms: nothing to pay
| Part | engines | result with guard + strict on vs. base |
|---|---|---|
| overhang_test.3mf | Classic, Ladder, Staged | identical faces (227 / 202 / 210), identical deviation (0.0246 mm), time within ±1 s; no guard line |
| knob | Classic, Ladder, Staged | identical (69 / 69 / 60 faces); no guard line |
| box, stepped, cylinder, sphere | Classic, Ladder | identical; no guard line |

So the guard stays **on by default as "warn"**: it costs under 0.05 s and never changed a result or raised a false alarm on
these 9 parts. Strict outlines changed **nothing on the real overhang file** (Classic, Ladder, Staged all identical), so it has not
yet earned a place as a default; it stays opt-in. The real file's numerals already pass the slab route's own check.

## 2. Where it sits: last rung, not a rung of its own
The guard runs once, after the shape is written and read back (the shape the user actually gets), just before the
face count and deviation report. It cannot go earlier: the volume of a half-built shape means nothing. It cannot be a
retry rung either, because the only thing below "fitted" on the ladder is "facets", and I could not find anything
cheaper in between:

| Cone retry tried (Classic) | faces | max dev | volume |
|---|---|---|---|
| as it is | 11 (10 NURBS) | 0.235 mm | −1.93 %, flagged |
| tolerance 0.05 / 0.1 | 11 | 0.237 mm | −1.94 %, **not** flagged (the allowance grows with the tolerance) |
| max_bend 30°, roughing on, primitives off | 11 | 0.235 mm | −1.93 %, flagged (no change) |
| patch size 0.15 | 97 | 0 | exact, but it is the faceted solid anyway |
| guard = fallback | 97 | 0 | exact (faceted) |

So "retry with other settings" does nothing for the cone: the choice is the fitted cone (1.9 % light) or the exact faceted
cone (97 faces). That is what fallback does, and it is why fallback stays opt-in: it trades 11 smooth faces for 96 flat
ones, which is not always what the user wants.

## 3. The cone: the real finding of this round
- A **true cone** (apex): 10 NURBS faces, 1.93 % light, 0.235 mm off (12× the tolerance). The apex is the cause.
- A **frustum** (cone with the tip cut off, either with a flat top or a small one): **98 faces, 96 of them flat
  triangles.** Nothing in Classic recognises a cone. Cylinders and spheres have primitives; cones and tori do not.
  These two parts are exact (0 mm) but are not engineering-grade: a CAD user wants 3 faces.

A **cone primitive** (axis from the lathe signals; radius linear along the axis; half-angle from a least-squares line in the
radius–axis plane) would fix both with one rung, and the guard would then have nothing to report. That is the worthwhile
next build; it is not in this release.

## 4. A second, free check: deviation against tolerance
The converter already measures the worst point against the mesh. The ratio of that to the tolerance, from these runs:

| run | max dev ÷ tol |
|---|---|
| cone, all engines | 12.4 |
| knob, Staged | 15.7 (0.40 mm; two facet regions) |
| knob, Classic / Ladder | 2.3 |
| overhang, all engines | 0.7 |
| box, cylinder, sphere, stepped | 0 – 1.4 |

The volume guard does **not** see the Staged knob (its volume is fine; the 0.40 mm error is local). A "worst point more
than 5 × the tolerance" warning would catch both the cone and the Staged knob, with no extra time (the number already exists)
and no false alarm in this set. This is four data points; it is a candidate, not a change. Marked in the TODO.

## 5. Why the guard misses a loose-tolerance cone
The allowance is 2 × tol × area + 0.2 %. At the default tolerance (0.019 mm) the cone's 1.93 % just trips it (limit 1.87 %). At
tolerance 0.05 it is allowed (the limit is 4.4 %), though the part is still 0.237 mm off. That is the guard working as
designed (it only promises the volume is as good as the tolerance allows) and is the reason to add the deviation ratio
above rather than tighten the guard.

## Decision
1. Volume guard: keep, default warn. Fallback stays opt-in.
2. Strict outlines: keep opt-in; not proven on a real file. Do not default it.
3. Next: a cone primitive (fixes the cone and frustum properly), then the deviation-over-tolerance warning.
4. Not tested here: Quad patches and v2 engines (no guard yet), Windows and macOS.
