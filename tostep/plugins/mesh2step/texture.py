# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Surface texture: found, then covered by a smooth skin laid over its peaks (0.11.4, OPTIONAL, off by default).

A stippled grip ("Glock grip"), knurling or a moulded texture is hundreds of small bumps. The patch fitter
cannot follow them inside the tolerance, so a textured area became either many tiny patches and facets or,
when the bumps were shallow, a smooth surface through their middle, which is the average height: the part
comes out a little smaller than the real one (S99: 0.19 % less volume than the scan).

With 'Texture' set to "peaks" the texture is found first and replaced by a smooth skin at the height of its
peaks, before anything else looks at the mesh. The patch fitter then sees a smooth surface and fits it with
a few patches. Nothing that touches another part (the outside of the bumps) moves inwards; the valleys between
the bumps are filled in, and the log says how deep they were.

How the texture is found (cheap: two sparse matrix products per pass and one window query, seconds):
  1. a low-pass copy of the surface (smoothing along the surface's direction only, enough passes to wash out
     bumps up to WINDOW mm across);
  2. every point's height above that copy, along its direction (d);
  3. in a WINDOW-mm circle round sample points: the spread of d (p95 - p5, the texture's depth) and its
     peaks (points higher than all their neighbours and well above the window's middle). Texture: deep enough to
     matter (half the tolerance or more), not deeper than the window is wide, and at least MIN_PEAKS peaks spread
     round the window both ways (a vent's rim, an edge or a seam line puts its few peaks along a line);
  4. opening (shrink then grow by one window): thin strips such as a vent's rim or a seam line are dropped,
     only areas at least a window wide in every direction stay texture;
  5. the skin: the smooth copy lifted to the mean height of the peaks (points higher than all their neighbours)
     in each window, blended in at the edge of the area.

Areas that are not texture are not moved at all. Off (the default) leaves the mesh exactly as before.
"""
from __future__ import annotations

import math
import time

import numpy as np
import scipy.sparse as sp

WINDOW = 1.5        # mm, radius of the window a texture is judged in (bumps up to about this far apart)
MIN_PEAKS = 4       # bumps a window must hold to count as texture
ROUND = 0.45        # how evenly they must be spread both ways (1 = a round cloud, 0 = a line, as on a vent's rim)
DENOISE = 4         # passes over the heights before they are judged (washes out point-to-point scanner noise)
MIN_AREA = 20.0     # mm^2, smaller textured areas are left alone
MAX_SAMPLES = 60000
DEBUG = None        # (tests / bench: a dict to receive the inner workings)


def _adjacency(F, n):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.sort(E, axis=1)
    E = np.unique(E, axis=0)
    A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    W = sp.diags(1.0 / np.maximum(deg, 1)) @ A
    return E, W


def _vertex_normals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    L = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(L, 1e-300)


def _taubin(X, W, its, lam=0.5, mu=-0.53, F=None):
    """Taubin smoothing. With F given, every point moves only along the surface's direction (recomputed every few
    passes), never sideways: plain Taubin slid the points along the surface too, so a bump's top ended up over
    the wrong spot of the smooth copy and its height read 0.16 mm instead of 0.24 on the synthetic grip."""
    N = _vertex_normals(X, F) if F is not None else None
    for k in range(its):
        if F is not None and k and k % 20 == 0:
            N = _vertex_normals(X, F)
        for c in (lam, mu):
            D = W @ X - X
            if N is not None:
                D = N * (D * N).sum(1)[:, None]
            X = X + c * D
    return X


def find_and_cover(V, F, tol, mode="peaks", log=None, window=WINDOW, min_area=MIN_AREA):
    """Returns (new vertices or None, stats dict). None = no texture worth covering (the mesh is left alone)."""
    log = log or (lambda s: None)
    t0 = time.time()
    V = np.asarray(V, dtype=float)
    F = np.asarray(F, dtype=np.int64)
    n = len(V)
    E, W = _adjacency(F, n)
    el = float(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1).mean())
    R = max(window, 4.0 * el)
    # plain (shrinking) smoothing along the normals: Taubin keeps the low frequencies on purpose and left 40 % of the
    # synthetic grip's 1.5 mm bumps in the smooth copy. The shrink it brings is in the copy only: the skin is the copy
    # plus the peaks' height above it, so it cancels
    its = int(np.clip(0.3 * (2.0 * R / el) ** 2, 20, 300))
    Vs = _taubin(V, W, its, lam=0.5, mu=0.5, F=F)
    Ns = _vertex_normals(Vs, F)
    d = ((V - Vs) * Ns).sum(1)
    # scanner noise is point-to-point; a texture spans several points. A few passes over the heights wash out the
    # noise and leave bumps a millimetre across (a 0.01 mm-noise cylinder otherwise came out "textured" all over)
    d_raw = d
    for _ in range(DENOISE):
        d = 0.5 * d + 0.5 * (W @ d)
    # the peaks: points higher than all their neighbours
    nbmax = np.full(n, -np.inf)
    np.maximum.at(nbmax, E[:, 0], d[E[:, 1]])
    np.maximum.at(nbmax, E[:, 1], d[E[:, 0]])
    is_peak = d > nbmax

    from scipy.spatial import cKDTree
    tree = cKDTree(V)
    step = max(1, n // MAX_SAMPLES)
    cid = np.arange(0, n, step)
    nb = tree.query_ball_point(V[cid], R)
    spread = np.empty(len(cid)); mid = np.empty(len(cid)); top = np.empty(len(cid))
    npk = np.zeros(len(cid), int); spread2 = np.zeros(len(cid))
    for i, j in enumerate(nb):
        q = d[j]
        p5, p50, p95, p99 = np.percentile(q, [5, 50, 95, 99])
        spread[i] = p95 - p5; mid[i] = p50
        jj = np.asarray(j)
        pj = jj[is_peak[jj] & (q >= p50 + 0.5 * (p95 - p50))]      # real bumps, not noise on the flat between them
        # the skin's height: the mean height of the peaks in the window ("the texture's peaks, averaged"), read from
        # the un-washed heights (washing halved the synthetic grip's 0.24 mm bumps)
        top[i] = float(d_raw[pj].mean()) if len(pj) >= 2 else p99
        npk[i] = len(pj)
        if len(pj) >= 3:
            # a texture's bumps are spread over the window both ways; a vent's or a step's lie along its rim
            X = V[pj] - V[pj].mean(0)
            X = X - np.outer(X @ Ns[cid[i]], Ns[cid[i]])
            ev = np.linalg.eigvalsh(X.T @ X)
            spread2[i] = math.sqrt(max(ev[1], 0.0) / max(ev[2], 1e-30))
    lo = 0.5 * tol
    hi = R                                             # deeper than the window is wide: a feature, not a texture
    cand = (spread >= lo) & (spread <= hi) & (npk >= MIN_PEAKS) & (spread2 >= ROUND)

    # opening on the sample points: a sample stays only if every sample within R is a candidate (shrink), then every
    # sample within R of a survivor comes back (grow). Thin rims, seam lines and the walls of vents drop out.
    ctree = cKDTree(V[cid])
    cn = ctree.query_ball_point(V[cid], R)
    core = np.array([cand[i] and cand[j].all() for i, j in enumerate(cn)], bool)
    keep = np.zeros(len(cid), bool)
    for i in np.flatnonzero(core):
        keep[cn[i]] = True
    keep &= cand | core
    if DEBUG is not None:
        DEBUG.update(npk=npk, spread2=spread2, cid=cid, spread=spread, mid=mid, top=top, cand=cand, core=core, keep=keep, d=d, d_raw=d_raw)

    stats = {"window_mm": R, "passes": its, "seconds": 0.0, "area_mm2": 0.0}
    if not keep.any():
        stats["seconds"] = time.time() - t0
        stats["why"] = (f"no texture deeper than {lo:.3g} mm (half the tolerance) found; the deepest bumps measured "
                        f"{float(np.percentile(spread, 99)):.3g} mm peak to valley")
        return None, stats

    # spread the per-sample answers to every point (nearest few samples), then soften the edge of the area
    dist, near = ctree.query(V, k=4)
    wts = 1.0 / np.maximum(dist, 1e-9)
    wts /= wts.sum(1, keepdims=True)
    w = (keep[near] * wts).sum(1)
    env = (top[near] * wts).sum(1)
    for _ in range(int(np.clip(R / el, 3, 12))):
        w = W @ w
        env = W @ env
    w = np.clip((w - 0.15) / 0.7, 0.0, 1.0)

    # area actually covered
    tri_w = w[F].mean(1)
    fa = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    area = float((tri_w * fa).sum())
    stats["area_mm2"] = area
    if area < min_area:
        stats["seconds"] = time.time() - t0
        stats["why"] = f"only {area:.1f} mm² looked like texture (under {min_area:g})"
        return None, stats

    skin = Vs + Ns * env[:, None]
    if mode == "mean":
        skin = Vs
    Vn = V + w[:, None] * (skin - V)
    inside = w > 0.99
    fill = (env - d_raw)[inside] if mode != "mean" else np.abs(d_raw[inside])
    lift = env[inside]
    stats.update({
        "depth_mm": float(np.median(spread[keep])),
        "depth_p95_mm": float(np.percentile(spread[keep], 95)),
        "valley_fill_max_mm": float(fill.max()) if fill.size else 0.0,
        "peak_cut_max_mm": float(max(0.0, -(env - d_raw)[inside].min())) if inside.any() and mode != "mean" else 0.0,
        "lift_mm": float(np.median(lift)) if lift.size else 0.0,
        "points": int(inside.sum()),
        "seconds": time.time() - t0,
    })
    return Vn, stats


def apply(m, tol, mode, log, unit=1.0):
    """Classic-engine hook: `m` is a trimesh mesh; returns it with the texture covered (or unchanged). `tol` is in the
    mesh's own units; `unit` is millimetres per mesh unit (a sliced run works on the file before it is scaled)."""
    if mode in (None, "", "off"):
        return m
    import trimesh
    Vn, st = find_and_cover(np.asarray(m.vertices), np.asarray(m.faces), tol, mode=mode, log=log,
                            window=WINDOW / unit, min_area=MIN_AREA / unit ** 2)
    if Vn is None:
        log(f"Texture: none covered ({st['why']}; {st['seconds']:.1f} s)")
        return m
    r = trimesh.Trimesh(Vn, np.asarray(m.faces), process=False)
    r.metadata.update(m.metadata)
    r.metadata["texture"] = st
    how = "over its peaks" if mode == "peaks" else "through its middle"
    if mode == "peaks":
        what = (f"valleys up to {st['valley_fill_max_mm'] * unit:.3f} mm deep are filled in, no peak sticks out of it by more "
                f"than {st['peak_cut_max_mm'] * unit:.3f} mm")
    else:
        what = f"bumps and valleys up to {st['valley_fill_max_mm'] * unit:.3f} mm are smoothed to their middle"
    log(f"Texture: {st['area_mm2'] * unit ** 2:.0f} mm² of surface texture found and covered by a smooth skin {how}; {what}. "
        f"Distances reported later are to this skin, not to the texture. ({st['seconds']:.1f} s)")
    return r
