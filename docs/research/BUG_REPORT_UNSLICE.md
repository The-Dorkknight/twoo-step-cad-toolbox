# Bug report from building Unslice, and what was done (0.12.5)

*8 December 2026. Source: the artifact "Twoo STEP bug report" (written while building Unslice 0.2.9 to 0.3.1 against 0.12.4-wip). Paper version 1.30, D49.*

| # | Issue | Kind | Found by | Done |
|---|---|---|---|---|
| 1 | Plug-ins with a kind but no `[web]` tab are left out of `KIND_TAB`, `KIND_NAME`, `NO_ORIG`, `NO_PREVIEW`, so the viewer opened on an `.stl` (HTTP 400) | contract | reproduced in a browser | fixed: kind lists filled from every plug-in with a kind, through its tab, `joins`, or `requires` |
| 2 | `--list-bodies` / `--skip-body` offered on commands whose inputs cannot have bodies chosen | contract | code | fixed: offered only for mesh/CAD inputs or a plug-in's own hooks |
| 3 | The job path filtered `exclude` for every plug-in except a hard-coded `scad2step` | contract | code | fixed: `[bodies] list / filter / own` in the manifest; `scad2step` says `own = true` |
| 4 | `[web]` must name a tab and always adds a button | contract | code | fixed: `[web] joins = "<tab>"` |
| 5 | The 40-minute budget covered only the fitting passes; the conversion ran 23 minutes more | fitter | one log | the log says what the budget covers; **not changed**: sewing is not counted |
| 6 | Sewing estimate "up to 145 s, it has not hung"; 15 minutes of silence | fitter | one log | estimate steeper above 20,000 faces; the line no longer promises "has not hung" there |
| 7 | A closed mesh from a plug-in was classed as a scan because 13 specks were dropped | fitter | one log | fixed: specks under 1 % of the triangles are not scan evidence |

## Notes

- **1 and 4.** The page builder now walks every usable plug-in. A tab-less plug-in's home tab is the one it names with `joins`, else the first tabbed plug-in in its `requires` chain. Unslice's workaround script (it registered its own kinds) can be removed, and keeps working if it stays.
- **3.** The shared filter still handles mesh and CAD. A plug-in's own `list` and `filter` receive its own input type (G-code, 3MF projects) and use the same card and the same safety (stale list, keep at least one).
- **5 and 6 are honesty fixes, not speed fixes.** The sewing time in the report (over 15 minutes for 45,785 faces) came from a laptop on battery at 0.4 to 3.4 GHz; the measured cloud figure is 6.7 s at 20,480 faces, which the new curve reproduces exactly, then grows with the cube. Nothing here was re-measured on the report's laptop. Counting face building and sewing against the budget would change what "budget" means for every saved profile, so it is left for a decision (TODO).
- **7.** Holes, non-manifold edges or more than 1 % of the triangles removed still count as scan evidence, so real scans are treated as before (the scan tests pass unchanged).

## Not checked

The report's Unslice plug-in itself (a drop-in, not in this repository). Issue 1 is covered by a test that builds the page with a tab-less sibling plug-in.
