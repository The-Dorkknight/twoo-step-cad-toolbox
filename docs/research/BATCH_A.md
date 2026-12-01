<!-- Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight) -->
<!-- Licensed under the PolyForm Noncommercial License 1.0.0. No warranty. -->

# Batch A (0.11.5-wip): alive lines, reductions that stay closed, "closed as an STL", lighter memory

TODO items A1 to A4, from [LESSONS_FROM_UNSLICE.md](LESSONS_FROM_UNSLICE.md). Built and measured 29 November 2026
on a 2-core cloud Linux machine, on synthetic meshes. New module: `tostep/core/meshnp.py` (NumPy mesh helpers).
Tests: `tests/test_batch_a.py` (9).

## A1. A line before every silent native step

pyfqmr (mesh reduction) and OpenCASCADE's sewing, face merging (unify) and Boolean fuse report nothing until they
end. A heartbeat thread keeps ticking, but the user cannot tell "slow" from "stuck". Now each such call is preceded by
one line, for example:

> reducing to 750,000 triangles (pyfqmr) (3,000,000 triangles): silent until it ends, about 8 s on a recent
> computer, up to 38 s on an old laptop — it has not hung

The line is only written when the step is expected to take 3 s or more (`TOSTEP_SILENT_ALL=1` writes them all).
"Old laptop" is 5 times the estimate, the project's own target (a 7th-gen Core i3 may be 5 times slower).

**The estimates were measured, not guessed** (except fuse):

| Step | Measured here | Model in `meshnp._model` |
|---|---|---|
| pyfqmr reduction | 1.3 M triangles 2.3–3.4 s; 3.9 M triangles 6.6–10.5 s | triangles / 400,000 s |
| sewing | 5,120 faces 0.37 s; 20,480 faces 6.7 s (grows faster than linear) | n/14,000 × max(1, n/5,120) s |
| unify (merge faces) | 24,000–34,000 faces/s; a 12,288-face box 0.41 s | faces / 25,000 s |
| fuse | **not measured** | faces / 2,000 s (a guess, said so in the code) |

Where: every pyfqmr call (`plain_reduce`, `reduce_within`, `reduce_regions`, `simplify_keep_features` in both
engines), `_join_or_sew`, `_build_faceted`, `_safe_unify` (both engines), `splitrun` stitching and fuse, the slab
route's fuse.

## A2. A reduction that stays closed

After pyfqmr the code used to rebuild the mesh with `trimesh` `process=True`, which merges vertices by a rounded
grid and can leave pinched edges and doubled faces, so a closed mesh came back open. `meshnp.clean_reduced` instead:
drops degenerate faces, drops **both** copies of a doubled face (the pair is a zero-thickness fin, not a surface),
joins only vertices that float32 makes one spot (what an STL will do anyway) and drops unused vertices. The closed
check is NumPy (`meshnp.closed`: every edge used exactly twice, once each way).

Six reductions of three closed noisy meshes (a noisy sphere 81,920 triangles; a marching-tetrahedra cone 268,136; a
marching-tetrahedra T-part 252,996), to a quarter and to a twentieth (`a2_reduce.py` on the bench):

| | Closed after the old rebuild | Closed after `clean_reduced` |
|---|---|---|
| 6 reductions | 3 of 6 (noisy sphere at 1/4, both T-part runs open) | **6 of 6** |

Guesstimate's `reduce_within` keeps halving while it stays within tolerance and closed; it used to stop at the first
opened result:

| Mesh | Before | After |
|---|---|---|
| noisy sphere | 81,920 → 40,960 (0.8 s) | 81,920 → **10,240** (1.4 s), within 0.097 mm |
| MT cone | 268,136 → 16,758 (4.0 s) | the same |
| MT T-part | **not reduced at all** (the first halving opened it) | 252,996 → **15,810** (4.2 s) |

`plain_reduce` falls back to the old rebuild and the existing repair if the new one is not closed (never seen here).
When a reduction opens, the log says so and keeps the last closed one.

## A3. "Closed" means closed as an STL

An STL stores positions only, as float32, so two vertices a hair apart become one when the file is read back, and a
mesh that was closed in memory can pinch. `meshnp.stl_closed` checks the mesh as an STL reader will see it (float32
join, every edge used twice). The hardpoint STL writer now logs "closed as an STL" or "NOT closed as an STL";
`splitrun` refuses to hand a piece to a worker that is not closed as an STL (it was going to fail there anyway).
Test: a cube with one vertex duplicated 1e-10 apart is closed in memory and pinched as an STL.

## A4. Less memory on big meshes

Measured peaks (resident memory) loading and preparing a scan:

| Mesh | Step | Before | After |
|---|---|---|---|
| 1.3 M triangle scan | `_load_mesh` | 1,957 MB | 1,320 MB |
| 2.6 M triangle scan | `trimesh.load` vs NumPy loader | 1,410 MB peak, 435 MB held | 938 MB peak, 90 MB held |
| 2.6 M triangle scan | whole preparation | 4,053 MB, ~20 s | default 2,972 MB / 18.3 s; low-memory 2,618 MB / 23.2 s |

The NumPy loader (`meshnp.load_mesh`) is **only used when memory is short** (`TOSTEP_PROFILE=potato`,
`TOSTEP_LOW_MEMORY=1`, or the mesh would need over a quarter of free RAM at 540 bytes per triangle), because
everything after loading rebuilds trimesh's caches anyway and the run was about 3 s slower with it. The default
path gains from dropping trimesh's caches before Taubin smoothing and before reduction (`classic._drop_caches`).
Dropping them before the scan assessment as well was tried and removed: 2 s for 90 MB.
`splitrun` now counts triangles from the STL header and measures volume in NumPy instead of loading a second mesh.

## Honesty ledger

* Synthetic meshes only; **S99 (the real reference scan) was not run here**, so its time, faces and memory with
  batch A are not known. The A2 gain is real on the meshes that opened before; on a mesh whose reductions already
  stayed closed nothing changes.
* The time model was measured on one 2-core machine; the fuse rate is a guess. On a 7th-gen i3 the "old laptop"
  figure (5×) is the project's target, not a measurement.
* Memory figures are peak resident set on Linux; Windows and macOS were not measured.
