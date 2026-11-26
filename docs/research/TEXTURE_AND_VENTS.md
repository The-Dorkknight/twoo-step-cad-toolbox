# Surface texture and ragged vents: two optional switches (0.11.4)

*25 November 2026. Asked for by the author after looking closely at the S99 soldering iron result: "the iron barrel vents are
quite messy and the iron has slight Glock grip texture on the STL ... look at texture recognition, then averaging the texture
peak and wrapping a surface patch over it." Both are **off by default** and live under Advanced.*

![A line along the synthetic grip: the skin over the peaks, the vent left alone; S99's height map below](images/texture-skin.jpg)

## 1. What the fitter does with a texture today

A freeform patch is a least-squares fit, and it stops when it is within the tolerance. A texture shallower than the tolerance
is fitted **through its middle** (the average height), so the part comes out a little small. A deeper one cannot be followed at
all, so the patch layout cuts it into small patches and facet regions.

## 2. How deep is S99's texture? (measured)

Height of every point above a smoothed copy of the scan (the lower half of the figure). The grip's texture is the faint mottle:
**about 0.02 to 0.04 mm from peak to valley**, roughly the scan's own noise. S99's tolerance is 0.082 mm, so this texture was
already inside it, and the fitter averaged it. That matches the volume: the STEP was 0.19 % under the scan, which over the
grip's surface is about 0.01 mm, half the texture's depth. The strong colours are the vents, the round recesses and the rims
of the long pocket. Those are features, not texture.

**So on S99 the new texture switch finds nothing to do, which is correct.** It says so in the log: "no texture deeper than 0.041 mm
(half the tolerance) found". The switch is for parts with a real texture (stipple, knurl, moulded grain), at least half the
tolerance deep.

## 3. Texture = peaks (texture.py)

1. **A smooth copy.** Plain smoothing, moving every point only along the surface's direction, with enough passes to wash out
   bumps up to 1.5 mm across. Two things that did not work: Taubin smoothing (it keeps low frequencies on purpose, so 40 % of
   the bumps stayed in the copy), and letting points slide sideways (a bump's top ended up over the wrong spot, and its height
   read 0.16 mm instead of 0.24). The plain smoothing shrinks the copy a little, but that cancels out, because the skin is laid
   at the copy *plus* the peaks' height above it.
2. **Heights**, washed with four light passes so that point-to-point scanner noise is not counted as texture.
3. **Windows** of 1.5 mm round sample points. A window counts as texture when:
   * its spread is at least half the tolerance and no deeper than the window is wide;
   * it holds at least 4 peaks (points higher than all their neighbours and well above the window's middle);
   * the peaks are spread round the window both ways. On a vent's rim, an edge or a seam line they lie along a line: a
     roundness of 0.01 against 0.92 on the grip.
4. **Opening**: shrink, then grow, by one window. Thin strips drop out, and only areas at least a window wide stay. Anything under
   20 mm² is left alone.
5. **The skin**: the smooth copy lifted to the **mean height of the peaks** in each window (the author's "averaging the texture
   peak"), blended in at the edge of the area. Raw heights are used here, because the washed ones halve the peaks.

**Synthetic grip** (a cylinder of radius 10 mm, 0.3 mm stipple bumps 1.5 mm apart, a 1 mm deep vent beside it, 0.01 mm noise,
335,000 triangles):

| | texture off | texture = peaks |
|---|---|---|
| faces | 18,128 (514 facet regions) | **132** (3 facet regions) |
| time (2 cores) | 612 s | **175 s** |
| original points outside the STEP | up to 0.078 mm (peaks cut) | **none** (0.000 mm) |
| valleys under the STEP | up to 0.074 mm | 0.278 typically, 0.335 at most (filled, by design) |
| skin height | – | 10.293 mm against peaks at 10.30 |
| vent | – | untouched (0 points moved) |

*Mean* puts the skin through the texture's middle, for when the average size matters more than the outside size.

Cost: about 18 to 23 s on 310,000 points here (one smoothing, one window pass), before anything else runs. A sliced job does
it once, on the whole part, before the cut. Done per piece, the two sides of a cut would get different skins and stop meeting.

## 4. Clean vents (classic.find_vent_walls)

**Is it risky?** The author asked, rightly, since the vents are ragged in the scan itself. The risk is in how far a wall may be
moved to make it flat, so that is bounded and logged:
* only after the normal flat-face search, and only on what it left over (no face it found is changed);
* points may move up to **3 times the tolerance** (VENT_TOL) onto the new wall, and the log says how far;
* only regions with **sharp edges nearly all round** (at most 20 % soft border). A fillet, a cylinder or a freeform area
  is never taken (test: a cylinder of 256 facets gains no flats);
* the final report still measures against the original mesh, so any cost shows there.

The search goes by distance only (a triangle may tilt up to 45°). With the normal flatness test, a ragged wall's tilted triangles
stopped the region one row short of its edge, the border looked soft, and the wall was dropped. On a pocket with 0.01 mm of
wobble that left 0 of 3,968 triangles found.

**Synthetic pocket** (12 × 4 × 4 mm in a box, walls wobbled at random, tolerance 0.023 mm):

| wobble (σ) | normal search | with clean vents |
|---|---|---|
| 0.01 mm | 0 % flat | 100 % (5 walls, 144.5 mm² of 144) |
| 0.02 mm | 0 % | 99 % (moved up to 0.069 mm) |
| 0.04 mm | 0 % | 0 %: too ragged to call flat at 3× (left as before) |

**Real S99, sliced in 2, both switches on** (here, 2 cores) against the same build with both off:

| | off | texture = peaks + clean vents |
|---|---|---|
| texture | – | none found (section 2) |
| vent walls made flat | – | 2 (17.0 and 46.3 mm², points moved up to 0.245 mm) |
| faces | 4,426 | 2,843 |
| time | 400 s | 357 s |
| deviation from the scan | mean 0.0234, max 0.206 mm | mean 0.0227, max 0.196 mm |
| volume against the scan | +0.25 % | +0.14 % |
| one closed valid solid | yes | yes |

**Read this carefully.** Most of the face difference is in piece 1, and piece 1 varies from run to run. The author's laptop got
2,872 faces with both switches off on the same build. So do not credit the 4,426 → 2,843 to the vents. What can be credited:
two ragged walls are now flat faces, and accuracy did not get worse. Only 2 walls qualified because most of S99's vents are
small and rounded, and their rims are soft rather than sharp all round. The test keeps them out on purpose.

## 5. Not done

* A texture *kept* as texture: a skin plus a separate texture map, or the texture rebuilt as real geometry. That would be the
  STEP Texturiser idea in reverse, and is not attempted.
* Window size is fixed at 1.5 mm. A coarse texture (knurl 3 mm apart) needs a bigger window. That is one constant to expose if a part
  needs it.
* Clean vents makes walls flat only. Round-ended slots (S99's long pocket) and cylindrical vent walls would need the same
  "ragged but sharp-edged" pass for cylinders.

Files: `tostep/plugins/mesh2step/texture.py`, `classic.find_vent_walls`, tests `tests/test_texture.py`,
`tests/test_clean_vents.py`. Settings: `texture` (off / peaks / mean), `clean_vents`; command line `--texture`, `--clean-vents`.
