# Fewer facets on a real scan: what the geometry check was really rejecting (24 November 2026)

*Twoo STEP CAD Toolbox 0.11.4. Written up the night it was measured. The test part throughout is the author's S99 scan
(620,944 triangles), sliced into 2 at x = -7.24 and converted with the Ladder engine as a scan, exactly as the app does it.*

After the lathe fix (SCAN_EDGES.md section 7b) the author's sliced S99 came back as one closed solid with clean turned
surfaces, but with 561 regions kept as triangles ("quite a lot more facets"). Piece 1 (the tip end) alone had **189 fitted
faces "fail the geometry check"** and become triangles. Three questions were set for this session: why do they fail; would
a patch wrapped over each clump of leftover facets, as a last step, clean them up (the author's idea); and can the pieces
be balanced so one core does not wait on the other (piece 1 took 335 s, piece 2 108 s).

## 1. The "geometry check" was mostly an area check, and it was wrong for small faces

Every built face is checked (classic `_face_ok`): it must be valid to OpenCASCADE **and** cover the same area as the mesh it
replaces, within 15 %. The second test is there to catch gross mistakes (a whole ball built where a corner patch belongs).
Recording why each face failed, on piece 1 (`scratchpad/probe/probe.py`):

| Why the face was rejected | Checks |
|---|---|
| area more than 15 % off the mesh's | **350** |
| never built | 24 |
| invalid to OpenCASCADE (4 NURBS, 2 extrusions) | 6 |

The rejected faces are **tiny**: median 0.68 mm², 90 % under 2.3 mm². Their areas were off by 17 to 42 % (quartiles 0.75
and 1.20 of the mesh area), every one with a single, ordinary outline. That is not an error: a face's boundary curves are
fitted only to within the tolerance (0.082 mm here), and on a patch 0.8 mm across, an edge moved by 0.08 mm changes the area
by about 20 %. The 15 % rule was rejecting small faces for what the tolerance allows everywhere else.

**Fix:** the area may also differ by the face's perimeter times the tolerance (on a big face that adds little; a whole ball
in place of a corner patch is still caught). On piece 1:

| | before | after |
|---|---|---|
| faces failing the check (first round) | 157 (+24, 4, 1 in later rounds) | **4** |
| NURBS faces | 212 | **389** |
| regions kept as triangles | 396 | **219** |
| mean / worst deviation from the mesh | 0.011 / 0.170 mm | 0.012 / 0.203 mm |

## 2. A patch over each clump of leftover facets: measured, not shipped

The idea: when the solid is finished, find connected clumps of triangle faces, take each out, cover the hole with one patch
whose edges are the clump's outline (OpenCASCADE's plate filler, `BRepOffsetAPI_MakeFilling`, the clump's inner points as
targets), sew it back, and keep it only if it stays within the allowance of the mesh. Measured on piece 1 after fix 1
(`scratchpad/probe/clusters.py`, `fill.py`):

* 4,387 triangle faces in **54 clumps**; 51 have one outline (a disc a patch can cover), 3 are rings.
* Most of the triangles are in two clumps: a **ring of 2,814 round the grip barrel** (dark in the picture below; a ring has
  two outlines and cannot take one patch) and a **disc of 622** whose plate fill alone took about ten minutes.
* Of the 25 small disc clumps (6 to 80 triangles), **10 filled within the 0.3 mm guesstimate allowance** (worst 0.27 mm),
  covering **174 of the 4,387 triangles (4 %)**; the others bulged off the mesh (0.35 to 0.87 mm), came out invalid, or did
  not build. A thousand target points instead of 200 changed nothing; a higher degree made it worse.

So on this part one plate per clump would remove 4 % of the triangles, at the cost of a whole-solid re-sew. It is left out
of the converter. What would work better is fitting the clumps with *several* NURBS patches, each to its share of the mesh
(what the surface fitter already does) but with the clump's outline fixed; the two big clumps are also where the fitter's
splitting stops at its 8-triangle minimum (`classic.py`, the refining passes). **The grip is the next thing to look at:** it
is a smooth barrel out of round by at most 0.19 mm, which freeform patches should follow well inside the 0.3 mm allowance,
yet it stays triangles (either the surface carries ribs or texture the scan shows, or the fitter gives it up for another
reason; not yet known).

## 3. Balancing the pieces

Piece 1 of S99 had the same number of triangles as piece 2 but **four times the creases** (edges sharper than 20 degrees:
3,054 against 764 on the 75,000-triangle pieces) and took three times as long; the time goes where the detail is. The cut
planner now counts a triangle on a crease 20 times when it decides where an equal share ends (`splitrun.FEATURE_WEIGHT`):
on S99 that moves the target from x = +7.5 to -1.8. On S99 the planner then still picks the thin neck at -7.24 (the quietest
place within a third of a piece of the target, and the best seam), so the weighting changes nothing on this part.

## 4. Two pieces against three, and what was kept

S99 converted here (2 cores, both busy) with every fix of the night in:

| | 2 pieces (cut at -7.24) | 3 pieces (cuts at -16.92 and 8.34) |
|---|---|---|
| time | **451 s** | 843 s |
| result | **one closed valid solid** | **not stitched** (sewing left an open shell; the union gave 7 solids) |
| faces | 5,024: 15 lathe/round, 670 NURBS, 270 regions as triangles | 23,436 |
| against the mesh | mean 0.021 mm, worst 0.203 mm, volume -0.086 % | |

For comparison, the same 2-piece job before the area fix (the author's run, 23 November): 561 regions as triangles, 384 NURBS.
Three pieces were slower and the middle cut ran through the grip, where the surface is freeform patches and triangles rather
than a clean turned section, and the seams would not close. **Kept:** the area allowance (section 1). **Not kept:** the patch
post-process (section 2) and the crease weighting of the cuts (section 3: `FEATURE_WEIGHT` is 0, the code stays for a part
where it matters, to be tested there first).

![S99 tip end before and after the area allowance](images/s99-facet-cleanup.jpg)

## 5. The grip: a moulding seam, and the real reason it stayed triangles (24 November 2026, morning)

The author photographed the real iron: the grip is **two moulded half-shells**, with a parting seam along the whole length,
a waisted finger shape and a button, not a turned barrel. In the scan the seam is there on both sides: the lengthwise edges
bent 4 to 20 degrees bunch up at about -100 and +105 degrees round the grip (588 such edges in one 10-degree sector against
26 in a typical one). It bends less than the sharp-edge angle (about 21 degrees for this mesh), so it was not an edge, but too
much for one smooth patch to drape over.

### Seam lines (`seams.py`)
A seam on a scan is a **band**, 0.5 to 1.4 mm wide (the bend is shared by neighbouring rows of triangles), not a line of
edges, which is why tracing single edges (Canny-style hysteresis, the first try) found only dashes under 4 mm. What works:

1. **ridge score:** each edge scores how much more it bends than the edges *parallel* to it a little to either side (against
   all the edges round it, every lengthwise edge of the thin tip scored: round-the-part edges beside it hardly bend);
2. **bands:** vertices whose edges score 4 degrees or more together, joined along the mesh; a band must hold a vertex of 12 or
   more, be long (50 typical edges, at least 2 % of the part), and thin across and through the surface (10 to 90 % spreads
   along its principal axes), after trimming it to its core so a button beside the seam does not widen it;
3. **one cut line per band:** the shortest path along the crest (edge cost: length / (1 + ridge score)), run on at both ends
   to the nearest real edge ahead (a step, the cut), and one line kept where two run side by side within 8 typical edges.

![Seam lines found on the two S99 pieces (red), with the sharp edges already known (blue)](images/s99-seams-found.jpg)

The lines are kept as edges where the mesh is split into smooth areas, and the reduction **cuts the mesh open along them**
(`classic._slit`: each point on a seam gets a copy per side), so the seam is a border it keeps point for point; the copies are
joined again by their identical coordinates. On by default on scans only (`seam_lines = auto`; `on`, `off`): a coarse CAD
cylinder's facet rows are long, straight, shallow creases too.

### Why the grip stayed triangles: a failed extrusion was thrown away whole
With the seams in, the grip was *still* triangles. Recording every region after the fitting passes showed why: the whole grip
(1,149 mm², 4,690 triangles) was **one region, claimed by the lathe-first step as an extruded surface** (the "1 extruded" in
every S99 log). That face came out invalid when built, and a failed swept face (lathe or extruded) went straight to triangles,
whole: the one-patch fallback other faces get was skipped for them ("a swept patch is far too big for that"). Now a failed swept
face is **cut into ordinary freeform patches** (the fitter's own layout) and fitted; patches that miss the passes' last limit
(1.5 x tolerance) become triangles as before.

![S99 grip before and after](images/s99-grip-fixed.jpg)

### Measured (piece 1 is the tip end with the grip; 2 cores)

| piece 1 | before (2am build) | swept fallback only | + seam lines |
|---|---|---|---|
| faces in the STEP | 4,797 | 2,118 | **2,006** |
| regions as triangles | 219 | 219 | **166** |
| NURBS faces | 389 | 393 | **510** |
| mean / worst from the mesh | 0.012 / 0.203 mm | 0.027 / 0.217 mm | 0.022 / **0.158** mm |
| time | 319 s | **169 s** | 251 s |

The fallback does most of it (the grip is patches, not 4,690 triangles); the seams add 53 fewer triangle regions and a
better worst point, for about 50 % more time on that piece (the slit keeps the triangles along the seams through the
reduction: 23,944 against 17,772). On piece 2 (the body) they are about neutral (55 regions of triangles against 51, worst
0.184 against 0.226 mm). The mean deviation rises because the grip is now freeform patches within the 0.3 mm guesstimate
allowance instead of the exact scan triangles.

**The whole sliced S99 job (2 pieces, 2 at a time, 2 cores):** **278 s** (451 s at 2am), one closed valid solid, **3,419
faces** (5,024), 786 NURBS (670), 224 regions as triangles (270), 13 lathe/round faces; mean 0.024, worst 0.196 mm from the
mesh, volume +0.10 %. Golden gate unchanged. Tests: `tests/test_seams.py` (both seams of a two-shell tube found, none on a
plain tube, the slit cuts and rejoins).

### Other improvements noticed along the way, not done yet
* **The grip as two shell halves:** the seams split the grip, but the halves are still fitted as many small patches, not one
  face each; a half-shell with a waist could be one lofted or swept face along the part.
* **Why the extruded claim was invalid at all:** the grip is not an extrusion (it is waisted), so the claim itself is doubtful;
  the extrusion test could require the cross-section to stay the same along the length, within the tolerance.
* **The time the slit costs:** reducing along the seam (keeping the line but not every point on it) would win back most of the
  50 %.
* **The −105 degree seam on piece 1** joins the grip's front edge on its way: the run-on to the nearest edge follows the shell's
  front shoulder, which is right for this part but is a choice worth a setting.
