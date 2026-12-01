# The experimental set (0.11.9): tilted cones, thread handling, a turned-part route

*1 December 2026. Part of paper version 1.25 (D44). Rule from the project owner: low-risk fixes go into Classic;
anything not battle-tested is an opt-in, asked about on the page like the scan and cone questions, with Classic as the fallback.*

## What went into Classic (low risk, no opt-in)

| Fix | Why it is low risk | Result |
|---|---|---|
| Arc fit must hug the boundary (`_arc_hugs`, 1.5 x tol) | It only refuses an arc that would have bulged | Rounded plate with a hole: 11 faces, 0 facets (was facets) |
| Cylinder witness only takes full rings (200 degrees) | It only stops partial arcs being claimed as whole cylinders | Fillet quarter-arcs no longer claimed |
| Volume check in Quad patches and v2 (warn only) | It never changes the STEP, only the report | Both now print the "Volume check" line |
| Worst-point note from 5 x tol (was 10 x, and needed a location) | Wording only | The thread's 5.2 x is now reported |

## What became an opt-in

| Setting | Classic (fallback) | Experimental | Asked on the page when |
|---|---|---|---|
| `cone_mode` (0.11.8, now any axis) | cones as strips or spheres | true cones, also on a slanted axis | a cone is found |
| `thread_mode` (new) | as before; one log line says a thread was seen | the threaded stretch kept as exact facets at once | a thread is found |
| `turn_mode` (new) | Classic fitting | Ladder lathe-first route when the mesh is a turned part | the engine is Classic and the mesh is turned |

All three default to "ask" in Settings; the command line defaults to classic.

## Measurements (this session's sandbox)

- **Tilted cone:** a 90 degree countersink on an axis 30 degrees off z: Classic 13 faces (5 NURBS), experimental 9 faces (true cone),
  max deviation 0.031 mm to 0.022 mm. Detection on torus, sphere, knob, gear, rod, housing, overhang, plate: no false cones.
  Method: smooth facet groups whose normals share one angle with a common axis (smallest principal direction of the normals).
- **Thread detection:** cut the part across its axis at 160 heights; the first harmonic of radius against angle has a phase that
  is a straight line in height. Rod: found, pitch 4.16 mm (true 4.0, 4 % high), 7 turns, 0.2 s. No hit on a cylinder, box, sphere,
  torus, gear, housing, knob, cone, plate, overhang. The centre must be fixed: re-centring on the outline hides the very bump looked for.
- **Thread handling:** the whole rod (5,900 of 6,028 facets) kept as exact facets: 38 s, 2,514 faces in the STEP, closed valid solid,
  volume +0.014 %. The 5.2 x tolerance worst point remains (two faces bridged a cusp, then rebuilt as facets). Classic on the same rod, same session (other jobs
  running beside it, so the time is a rough guide): 1,070 s (18 min), 1,305 faces (388 NURBS, 244 facet regions). So about 28 times
  faster, with more but exact faces and the same worst point. Earlier quiet-machine runs were 45 to 80 s; the gap between those and
  today's 18 min is not explained. A true helical surface was **not** built.
- **Turned-part route:** torus on Classic engine: 56 NURBS, 30 s, max dev 0.049 mm. With `turn_mode` experimental: 9 faces, 7 s,
  max dev 0.015 mm. Plate, housing, rod, gear: not turned, stay on Classic.

## Not done

- **Lathe profile cut-points** (adding the cut chain's points to the profile fit): not built; the turned-part route already fixes the
  case that motivated it. Left on the TODO.
- Helical sweep for threads; partial cone rings; Classic as the manifest default is unchanged (the turned-part opt-in is the answer for now).
- The housing's last facet region is still there in Classic.

## Tests and gates

`tests/test_experimental_set.py` (10), golden cases `torus-classic` and `torus-turned` (16 cases).
