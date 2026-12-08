# STL out, and leaving bodies out, in the OpenSCAD converter (0.12.3)

*6 December 2026 (user request: "make the scad app also have an STL output option as often it would be nice to print directly. Is there a way of deselecting bodies"). Paper version 1.28, D47.*

## What was asked

1. Print straight from an OpenSCAD model without a trip through OpenSCAD's own export.
2. Choose which of a model's separate bodies end up in the result (a plate of parts, a test jig with its pins).

## STL

The model is built once as exact CAD (as before). The STEP is written from it, and so is the STL, by cutting the **true** surfaces into triangles at the quality asked for:

| Quality | Largest distance of a flat triangle from the true surface | Largest angle between neighbours |
|---|---|---|
| Draft | 0.1 mm | 0.5 rad |
| Normal (default) | 0.02 mm | 0.3 rad |
| Fine | 0.005 mm | 0.15 rad |

The distance is never made finer than a thousandth of the part's size, and the mesher gets a smallest element of twice the distance (the same guard as the mesh2step plug-in, so one sliver face cannot keep it going for ever). The file is a binary STL written by OpenCascade, which shares the cut points along every edge between two faces; a closed solid therefore gives a closed mesh.

The page has **Write: STEP / STL / STEP and STL**. "STL only" keeps no STEP in the output folder (the STEP is still made in the work folder, so Preview 3D and the checks work). The command line has `--stl`, `--stl-only` and `--stl-quality`.

Why not OpenSCAD's own STL? OpenSCAD's STL has the flat facets the model's `$fn` gave it: a cylinder of `$fn=48` is a 48-sided prism. Here a round hole is cut at 0.02 mm, so the printed hole is rounder than the facets OpenSCAD would give unless `$fn` is set high (which makes OpenSCAD slow). The price is a bigger file than a coarse `$fn`; "Draft" brings it back down.

## Bodies

After the build, the solids of the result are the bodies. They are numbered **left to right, then front to back, then bottom to top** (on the rounded corner of each box), so "body 3" is the same body each time the same model is built. The page's **List the bodies** button builds the model and shows each body as a small shaded picture with its size, volume and face count and a tick box; unticked bodies are left out of the STEP and the STL. Nothing is unticked until the person does it. On the command line `--list-bodies` prints the same table and `--skip-body N` (repeatable) leaves bodies out.

The built shape is kept in the work folder (BREP, with the modification times of every file the model uses), so choosing bodies and then converting builds the model **once**. Touching the model, a library it uses, a Customizer value, the units or the polygon setting makes the kept shape and the list out of date: the page then refuses to convert with the old ticks and says so, rather than leave out the wrong thing. The comparison with OpenSCAD's own render is skipped when bodies were left out, because the two would differ on purpose.

What it cannot do: a body is a connected piece of solid. Two parts that touch or overlap in the model are one body. To separate them, leave a gap in the model or use OpenSCAD's own `*` (disable) modifier.

## Checked

`tests/test_scad_stl_bodies.py` (6, no OpenSCAD needed, they use a .csg): bodies listed in order with a preview; STL binary, closed (every edge used once each way) and the right size; finer quality gives more than three times the triangles; a left-out body is absent from STEP and STL and the volume is right; every body left out is a plain message; choose-then-convert does not parse the model again, and a touched model does. Two server tests (`tests/test_tabs.py`): bodies listed through the real routes, then an STL-only job with one body left out (no STEP left in the output folder, a binary STL to download), and a STEP-and-STL job. The page was driven in a real browser: six bodies listed with pictures, two unticked, converted, both downloads offered, no script errors.

## Not checked

Not run on a model made by a real OpenSCAD (none reachable from the build machine): the .csg stand-ins have the same structure as OpenSCAD's CSG export, but a model with `import()`, text or `minkowski` goes through the mesh route, and its bodies are listed from the same mesh. The STL was checked closed by the app's own test, not by a slicer; open it in your slicer once to be sure. Very large models make a very large STL at "Fine".
