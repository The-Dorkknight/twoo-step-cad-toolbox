# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""A cheap slice-and-stitch test bench (0.11.4).

The part is a square bar, 152 x 20 x 20 mm (about 40,000 triangles at the default 0.8 mm, 18,000 at --quick):

      clean     ORGANIC     clean      ORGANIC      clean      ORGANIC     clean
     0 ... 18  18 ... 42  42 ... 64   64 ... 88   88 ... 110 110 ... 134 134 ... 152 mm
       peg 1       |cut        peg 2       |cut        peg 3       |cut        peg 4

* The three organic bands are made like a scan of something organic: a smooth random bulge (a few tenths of a
  millimetre, several tolerances) plus scanner noise (a few hundredths), both fading to nothing at the band's ends,
  so the bar's flat faces and sharp edges come back cleanly outside them.
* Each clean band carries one alignment point: a flat-topped round boss, 1 mm high (a 2 mm radius plateau, a 4 mm
  radius foot), on a different face each time (+z, +y, -z, -y) so a piece that is shifted, turned or flipped shows.
* The bench cuts in the MIDDLE of each organic band (the worst place: the seam runs through the roughest surface),
  converts the four pieces (side by side or one at a time), stitches them and checks the result against the clean
  bar: a closed valid solid, the volume, the deviation in the clean bands, in the organic bands and in a window around
  each seam, and where each alignment point's plateau ended up.

    python tools/slicebench.py                 # the whole bench, pieces side by side if the computer is up to it
    python tools/slicebench.py --parallel 1    # one piece at a time (what a slow computer does)
    python tools/slicebench.py --quick         # a coarser bar, for the test suite
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time

import numpy as np
import trimesh

LENGTH = 152.0
HALF = 10.0
BANDS = ((18.0, 42.0), (64.0, 88.0), (110.0, 134.0))
PEG_X = (9.0, 53.0, 99.0, 143.0)
PEG_FACES = ((0, 0, 1), (0, 1, 0), (0, 0, -1), (0, -1, 0))      # +z, +y, -z, -y
PEG_H, PEG_R1, PEG_R2 = 1.0, 2.0, 4.0


def _lattice(h):
    nx = max(8, int(round(LENGTH / h)))
    m = max(8, int(round(2 * HALF / h)))
    hx, hy = LENGTH / nx, 2 * HALF / m
    idx, pts = {}, []

    def vid(i, j, k):
        key = (i, j, k)
        if key not in idx:
            idx[key] = len(pts)
            pts.append((i * hx, -HALF + j * hy, -HALF + k * hy))
        return idx[key]

    tris = []

    def quad(a, b, c, d, out):                # outward = the side the normal points to
        for t in ((a, b, c), (a, c, d)):
            p = np.array([pts[t[0]], pts[t[1]], pts[t[2]]])
            n = np.cross(p[1] - p[0], p[2] - p[0])
            if np.dot(n, out) < 0:
                t = (t[0], t[2], t[1])
            tris.append(t)

    for j, out in ((0, (0, -1, 0)), (m, (0, 1, 0))):                 # y faces over (i, k)
        for i in range(nx):
            for k in range(m):
                quad(vid(i, j, k), vid(i + 1, j, k), vid(i + 1, j, k + 1), vid(i, j, k + 1), np.array(out, float))
    for k, out in ((0, (0, 0, -1)), (m, (0, 0, 1))):                 # z faces over (i, j)
        for i in range(nx):
            for j in range(m):
                quad(vid(i, j, k), vid(i + 1, j, k), vid(i + 1, j + 1, k), vid(i, j + 1, k), np.array(out, float))
    for i, out in ((0, (-1, 0, 0)), (nx, (1, 0, 0))):                # the two ends over (j, k)
        for j in range(m):
            for k in range(m):
                quad(vid(i, j, k), vid(i, j + 1, k), vid(i, j + 1, k + 1), vid(i, j, k + 1), np.array(out, float))
    return np.array(pts), np.array(tris)


def _smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def make_bar(h=0.8, seed=7, bulge=0.25, noise=0.05, pegs=True):
    """(noisy bar, clean bar with the pegs, info). Both are closed, outward-facing meshes in millimetres."""
    P, F = _lattice(h)
    rng = np.random.default_rng(seed)
    V = P.copy()
    if pegs:
        for x0, n in zip(PEG_X, PEG_FACES):
            n = np.array(n, float)
            on_face = np.abs(P @ n - HALF) < 1e-6
            c = np.array([x0, 0.0, 0.0])
            r = np.linalg.norm((P - c) - np.outer((P - c) @ n, n), axis=1)
            dz = PEG_H * _smoothstep((PEG_R2 - r) / (PEG_R2 - PEG_R1))
            V[on_face] += np.outer(dz[on_face], n)
    truth = trimesh.Trimesh(V.copy(), F.copy(), process=False)
    nrm = np.array(truth.vertex_normals)
    disp = np.zeros(len(V))
    for (x0, x1) in BANDS:
        sel = (V[:, 0] > x0) & (V[:, 0] < x1)
        w = np.sin(np.pi * (V[sel, 0] - x0) / (x1 - x0)) ** 2
        f = np.zeros(sel.sum())
        for _ in range(5):                                  # a smooth random field: 5 waves of 6 to 20 mm
            k = rng.normal(size=3)
            k *= (2 * np.pi / rng.uniform(6.0, 20.0)) / np.linalg.norm(k)
            f += rng.uniform(0.5, 1.0) * np.sin(V[sel] @ k + rng.uniform(0, 2 * np.pi))
        f = bulge * f / np.sqrt(5.0 / 2.0 * 0.75)
        disp[sel] = w * (f + noise * rng.normal(size=sel.sum()))
    noisy = trimesh.Trimesh(V + nrm * disp[:, None], F.copy(), process=False)
    info = {"bands": BANDS, "cuts": [0.5 * (a + b) for a, b in BANDS],
            "pegs": [{"centre": [x, 0.0, 0.0], "normal": list(n)} for x, n in zip(PEG_X, PEG_FACES)],
            "clean": [(0.0, BANDS[0][0]), (BANDS[0][1], BANDS[1][0]), (BANDS[1][1], BANDS[2][0]), (BANDS[2][1], LENGTH)]}
    return noisy, truth, info


# ------------------------------------------------------------------------------------------- the checks
def _region_stats(noisy, tm, n=60000):
    pts, _ = trimesh.sample.sample_surface(noisy, n, seed=11)    # (seeded: an unseeded draw moved the worst point 0.214 to 0.242 mm between runs)
    d = np.concatenate([trimesh.proximity.closest_point(tm, pts[i:i + 500])[1] for i in range(0, len(pts), 500)])
    return pts, d


def analyse(step_path, noisy, truth, info, tol, log=print):
    from tostep.plugins.mesh2step import classic as c
    shape = c.read_step(step_path)
    tm = c.shape_to_mesh(shape, max(tol * 0.2, 1e-3))
    res = {"drawn_area_ratio": float(tm.area / c._area(shape)) if hasattr(c, "_area") else None}
    pts, d = _region_stats(noisy, tm)
    x = pts[:, 0]
    margin = 1.5

    def reg(mask):
        return {"n": int(mask.sum()), "mean": float(d[mask].mean()) if mask.any() else float("nan"),
                "max": float(d[mask].max()) if mask.any() else float("nan")}
    clean = np.zeros(len(x), bool)
    for a, b in info["clean"]:
        clean |= (x > a + margin) & (x < b - margin)
    organic = np.zeros(len(x), bool)
    for a, b in info["bands"]:
        organic |= (x > a + margin) & (x < b - margin)
    seam = np.zeros(len(x), bool)
    for cx in info["cuts"]:
        seam |= np.abs(x - cx) < 2.0
    res.update(all=reg(np.ones(len(x), bool)), clean=reg(clean), organic=reg(organic), seam=reg(seam))
    # the alignment points: where the plateau of each boss ended up, by area-uniform samples of the result
    spts, _ = trimesh.sample.sample_surface(tm, 400000, seed=12)
    errs = []
    for peg in info["pegs"]:
        n = np.array(peg["normal"], float)
        c0 = np.array(peg["centre"], float)
        rel = spts - c0
        h = rel @ n - HALF
        inplane = rel - np.outer(rel @ n, n)
        r = np.linalg.norm(inplane, axis=1)
        sel = (h > 0.85 * PEG_H) & (r < PEG_R2 + 1.0)
        if sel.sum() < 20:
            errs.append(None)
            continue
        cen = spts[sel].mean(0)
        e = cen - np.array([cen @ n]) * n - (c0 - (c0 @ n) * n)
        errs.append(float(np.linalg.norm(e)))
    res["alignment_mm"] = errs
    res["faces"] = c._count_faces(shape)
    res["solid"] = bool(any(True for _ in c._explore(shape, c.TopAbs_SOLID)) and c._sealed(shape))
    res["volume_step"] = float(c._volume(shape)) if res["solid"] else None
    res["volume_input"] = float(abs(noisy.volume))
    res["volume_truth"] = float(abs(truth.volume))
    return res


def verdict(res, tol, h=0.8):
    """(passed, [reasons it did not])."""
    why = []
    if not res["solid"]:
        why.append("the result is not one closed valid solid")
    if res["volume_step"] and abs(res["volume_step"] - res["volume_input"]) > 0.01 * res["volume_input"]:
        why.append("the volume is more than 1 % off the input's")
    if res["clean"]["max"] > 3 * tol:
        why.append(f"the clean bands are {res['clean']['max']:.3f} mm off (limit {3 * tol:.3f})")
    if res["seam"]["mean"] > 2.0 * res["organic"]["mean"] + 0.02:
        why.append("the seams are rougher than the organic bands around them")
    for i, e in enumerate(res["alignment_mm"]):
        if e is None:
            why.append(f"alignment point {i + 1} was not found in the result")
        elif e > max(0.25, 0.2 * h):
            why.append(f"alignment point {i + 1} is {e:.3f} mm out of place")
    return not why, why


# ------------------------------------------------------------------------------------------- the run
def run_bench(parallel="auto", h=0.8, workdir=None, baseline=False, log=print, params_extra=None):
    from tostep.plugins.mesh2step import coerce, splitrun
    work = workdir or tempfile.mkdtemp(prefix="slicebench_")
    os.makedirs(work, exist_ok=True)
    noisy, truth, info = make_bar(h=h)
    src = os.path.join(work, "bar.stl")
    noisy.export(src)
    truth.export(os.path.join(work, "bar_truth.stl"))
    log(f"The bar: {len(noisy.faces):,} triangles, 3 organic bands, 4 alignment points; cuts at "
        + ", ".join(f"x = {x:.0f}" for x in info["cuts"]))
    p = dict(coerce({}), mode="surface", **(params_extra or {}))
    diag = float(np.linalg.norm(noisy.extents))
    tol = 5e-4 * diag
    out = os.path.join(work, "bar_sliced.step")
    t0 = time.time()
    rep = splitrun.convert_split(src, out, p, 1.0, len(info["cuts"]) + 1, parallel_setting=str(parallel), log=log,
                                 cuts=info["cuts"], workdir=os.path.join(work, "pieces"), keep=True)
    wall = time.time() - t0
    res = analyse(out, noisy, truth, info, tol, log)
    res.update(wall_s=wall, stitched="NOT stitched" not in rep.route, route=rep.route, tol=tol, parallel=str(parallel),
               triangles=len(noisy.faces), report_max_dev=rep.max_dev, report_mean_dev=rep.mean_dev)
    if baseline:
        from tostep.plugins.mesh2step import engines
        t1 = time.time()
        b_out = os.path.join(work, "bar_whole.step")
        engines.convert(src, b_out, {"tol": 0.0}, "classic", log=lambda s: None, progress=lambda f: None)
        res["baseline_s"] = time.time() - t1
        res["baseline"] = analyse(b_out, noisy, truth, info, tol, log)
    ok, why = verdict(res, tol, h)
    res["passed"], res["why_not"] = ok, why
    res["workdir"] = work
    return res


def table(res):
    def line(name, r):
        return f"  {name:<22s} {r['n']:>6d} pts   mean {r['mean']:.4f} mm   max {r['max']:.4f} mm"
    out = [f"Result: {res['route']}  |  {res['faces']} faces  |  closed solid: {'yes' if res['solid'] else 'NO'}  |  "
           f"wall {res['wall_s']:.0f} s ({'one piece at a time' if res['parallel'] == '1' else 'pieces side by side: ' + res['parallel']})",
           f"  volume: input {res['volume_input']:.1f}  STEP {res['volume_step'] or float('nan'):.1f}  truth {res['volume_truth']:.1f} mm³",
           f"  deviation of the INPUT scan from the STEP (tolerance {res['tol']:.3f} mm):",
           line("clean bands", res["clean"]), line("organic bands", res["organic"]),
           line("around the seams", res["seam"]), line("everywhere", res["all"]),
           "  alignment points (where each boss plateau is, error in mm): "
           + ", ".join("not found" if e is None else f"{e:.3f}" for e in res["alignment_mm"])]
    if "baseline" in res:
        out.append(f"  (the same bar converted whole: {res['baseline_s']:.0f} s, {res['baseline']['faces']} faces, "
                   f"clean max {res['baseline']['clean']['max']:.4f}, organic mean {res['baseline']['organic']['mean']:.4f} mm)")
    out.append("  " + ("PASS" if res["passed"] else "FAIL: " + "; ".join(res["why_not"])))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Slice-and-stitch test bench: a bar with three organic bands.")
    ap.add_argument("--parallel", default="auto", help="pieces at a time: auto, 1, 2, 3, 4")
    ap.add_argument("--quick", action="store_true", help="a coarser bar (1.2 mm triangles) for the test suite")
    ap.add_argument("--baseline", action="store_true", help="also convert the bar whole, for comparison")
    ap.add_argument("--keep", default="", help="folder to keep the bar, its pieces and the STEP files in")
    ap.add_argument("--json", default="", help="write the numbers here")
    a = ap.parse_args(argv)
    res = run_bench(parallel=a.parallel, h=1.2 if a.quick else 0.8, workdir=a.keep or None, baseline=a.baseline)
    print(table(res))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
