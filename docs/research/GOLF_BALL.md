# The golf ball: a sphere face read back as its own complement (0.12.6)

*8 December 2026. A tape dispenser STL (7,450 triangles, 138 x 125 x 62 mm) came out of both versions wrapped in a ball "below the top of the curved edge". Paper version 1.31, D50.*

## What happened

The fitter recognised two patches of the rounded lip as spheres (radius about 69.9 mm, centred on the part's axis, 201 mesh vertices within 0.15 mm of the sphere, z 34 to 60 mm). Each face was built correctly in memory: its area matched the mesh patch to within 1 mm² on the build checks. The solid is then written to STEP and read back, and each sphere face came back as **the whole sphere minus the patch**: 61,267 mm² (a full sphere of that radius is 61,400 mm²) instead of about 300 mm².

A face whose outline is a single loop around the pole of a sphere, with no seam to cross, is the same loop for the patch and for its complement. The file does not say which side is meant unless the loop's direction is kept, and it was not kept through the write and read.

## Why nothing stopped it

The result was closed, passed the geometry check, could be drawn, and covered every mesh triangle (a whole sphere covers everything). The "faces that cannot be drawn" check compares a face's meshed area to its exact area, and those agree for the complement. The deviation figure is measured from the mesh to the STEP, so a skin lying away from the mesh does not count (max 0.29 mm was reported). Only the volume check saw it (+2,401 %, "inside out") and it was set to warn.

## The fix

`_stray_faces` runs in the same round-trip check, after the coverage check: every curved face read back is sampled (up to 40 points) and measured against the mesh. A face with points farther than three times the tolerance (plus the mesh's own chord sag) lies away from the mesh; the region its outline sits on is blamed and rebuilt as exact facets, the way the other round-trip failures are handled.

| | before | after |
|---|---|---|
| Volume against the mesh | +2,401 % (inside out) | +0.06 % |
| Faces | 1,996 (two of them full spheres) | 2,491 (9 rebuilt as facets) |
| Max deviation | 0.29 mm | 0.23 mm |
| Time | 76 s | 96 s (this machine, 2 cores) |

## Not reproduced exactly

The log supplied came from the Ladder engine and ended with "kept the plain fitter's result" (325 faces). On the build machine the Ladder engine produced 701 faces and no ball, and the default engine produced the ball. The fix is in the check every fitter route uses, and a test builds the situation directly (a whole-sphere face against the mesh of a cap: caught; the cap itself: not caught). The original run on the user's laptop was not repeated.

## Limits

- The lip is now exact facets where the sphere would have been; the sphere is not kept. Finding why the writer loses the direction of a pole-closing loop would keep it exact (TODO).
- The volume check still only warns by default; a large volume error now rarely gets that far, but the default could be stricter (TODO).
