# Choosing bodies before converting, in every tool (0.12.4)

*8 December 2026 (user request: "lets add that body select functionality to all tools but do it where cheap, pre conversion"). Paper version 1.29, D48.*

## What was asked

The OpenSCAD tab (0.12.3) can list the separate bodies of a model and leave some out. Do the same in the other tools, and do it cheaply: before any conversion starts.

## The idea: leave them out of the input

Every tool takes a mesh or a CAD file. So instead of teaching each tool to skip bodies, the unticked bodies are removed from the **input file** and the tool is given the smaller file.

| Tool | What the file is | What "a body" is | Listing reads |
|---|---|---|---|
| Mesh to STEP | STL, OBJ, PLY, 3MF, OFF | a connected piece of surface | the triangles once |
| CAD to STEP | STEP, IGES, BREP, zipped STEP | a solid (a surface model with no solids: its shells) | the file once |
| Jetwash | STEP, or a mesh | the same two rules | the same |
| OpenSCAD | .scad, .csg | a solid of the built model | the build (as in 0.12.3) |
| Image to STEP, Hardpoints | a photo / a labelled STL | not applicable | not offered |

**Cheap** here means: no repair, no sewing, no fitting, no meshing apart from a coarse picture per body. For a mesh, corners at the same place are joined, then connected pieces are found with one sparse-graph pass. The listing and the filtering each take **0.2 s for 82,000 triangles and 0.7 s for 246,000 triangles in 12 bodies** on the build machine. A mesh comes back as a binary STL; CAD comes back as a STEP of the kept solids (same shapes, no repair).

![The Bodies card on the Convert, CAD and Jetwash tabs](../images/bodies_all_tools.webp)

## Numbering

The same rule as the OpenSCAD tab: sorted by bounding-box corner, left to right, then front to back, then bottom to top (rounded to a thousandth of a millimetre so rounding noise never reorders). So "body 3" is the same body each time the same file is listed, and the numbers can be used on the command line.

## Safety

- The page asks the server to list in the background; the picture list is only used while the same file is chosen. Choosing another file clears it, and running with a list that belongs to another file is refused with a sentence.
- The job carries the number of bodies that were listed. If the file has a different number when the job starts (it changed on disk), the job stops with "the list is out of date" instead of leaving out the wrong thing.
- Unticking everything is refused on the page and again on the server.
- Nothing is unticked until the person does it; with no list, nothing changes from before.

## Where it is

- `tostep/core/bodies.py`: `list_bodies(path)` and `filter_file(path, exclude, out_dir, expect_count)`.
- Server: `/api/bodies/start`, `/api/bodies/state`; the job's `exclude` and `exclude_of` parameters are applied before the worker starts (the OpenSCAD tab keeps its own, because it builds the shapes itself).
- Page: one card, `bpMount(tab, verb)`, added to the Convert, CAD and Jetwash tabs by one line each.
- Command line, for `convert`, `cad` and `wash`: `--list-bodies` prints the numbered list and stops; `--skip-body N` (repeat) leaves bodies out.

## A bug found on the way

Converting a mesh with **two or more separate bodies** in faceted mode stopped with `TopoDS::Solid` (a type mismatch): OpenCASCADE's solid fixer handed back a compound, and the converter cast it to a single solid. It now takes the solids out of the compound. Single-body meshes were never affected. This is fixed in `mesh2step/classic.py` and is covered by the new tests.

## Tests

`tests/test_bodies_all_tools.py` (13): mesh order and volumes, leaving one out, everything unticked, a stale list, a STEP of three solids, touching parts are one body, an unknown type gets a sentence, the server's mesh / CAD / stale-list jobs. The page was also driven in a real browser (Chromium) on the Convert, CAD and Jetwash tabs: list, untick, convert, no script errors.

## Limits

- A body is a connected piece: parts that touch are one body (a mesh is cut by connected surface, a STEP by solid).
- A STEP with one solid made of several lumps is one body.
- Colours and assembly structure in a STEP are dropped from the kept bodies (the same as a conversion does).
- Not tried on a large real-world assembly or a real 3D scan with thousands of loose specks (over 400 bodies the page says to convert the file whole).
