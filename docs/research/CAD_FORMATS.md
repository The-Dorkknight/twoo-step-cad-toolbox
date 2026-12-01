# CAD to STEP: IGES and the other STEP-adjacent formats (0.12.0)

*1 December 2026. Paper version 1.26 (D45). New plug-in `cad2step` (tab "CAD → STEP", command `tostep cad`).*

## What it reads

| Format | How | Notes |
|---|---|---|
| IGES (.igs, .iges) | OpenCASCADE `IGESControl_Reader`, units forced to mm | Often loose surfaces, not solids: sewn together and made into a solid when they close up |
| OpenCASCADE BREP (.brep, .brp) | `BRepTools.Read` | Exact; what FreeCAD and many OCC tools use between steps |
| STEP re-save (.stp, .step, .p21) | `STEPControl_Reader`, then write AP214 in mm | Normalises other schemas and units; repairs |
| Wrapped STEP (.stpz zip, .gz) | unpacked to a temporary folder first | The file inside is found by name, then read by content |

The file's type is decided by its content (the first lines), then by its name, so a mislabelled file still reads.

## What it will not read, and why

SAT (ACIS), Parasolid (.x_t, .x_b), JT, CATIA, SolidWorks (.sldprt), Inventor (.ipt), Fusion (.f3d), Rhino (.3dm), DWG:
OpenCASCADE cannot read them (they need their makers' kernels). The plug-in says so in one sentence and tells the user to save STEP or IGES from the program that made the file. Nothing is guessed.

## Steps

1. Unwrap, sniff the type, read (units to mm).
2. Repair (`ShapeFix_Shape`): gaps, edge order, tiny edges (switchable).
3. If there is no solid: sew faces (`sew_tolerance`, default 0.01 mm), turn each closed shell into a solid (`ShapeFix_Solid`), keep only solids that pass the geometry check. Open surfaces stay surfaces, with a note saying so and how many free edges were left.
4. Check, measure the volume, write STEP AP214 in mm.

## Measured (a 40 x 30 x 20 mm block with a 12 mm hole, made in OpenCASCADE, written to each format)

All six files (IGES solid, IGES surfaces only, BREP, STEP, .stp.gz, .stpz) give one valid solid, 7 faces, volume 21,787 mm3 within 0.2 % of the original (test `tests/test_cad2step.py`). IGES surfaces: 7 faces, 0 shells in, 1 solid out.

## Limits

Tested on one synthetic part per format, written by OpenCASCADE itself; real IGES from SolidWorks, CATIA or Rhino files has trimmed-surface and tolerance problems that this has not met. The sew tolerance is the knob for those. Colours and assembly structure are not carried (shapes only). A file in inches is converted by the unit flag in the file; a file that lies about its units is not detected.
