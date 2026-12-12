# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Even-odd point-in-polygon tests in plain NumPy: a drop-in for `matplotlib.path.Path(poly).contains_points(pts)`.

Why this file exists: the Classic engine and the v2 fitter only ever used ONE thing from matplotlib, this test. matplotlib was
not in requirements.txt at all; it came in through VTK (a dependency of the full `cadquery-ocp` wheel, ~640 MB that nothing here
uses). Moving to `cadquery-ocp-novtk` drops VTK, so this takes matplotlib's place.

It follows matplotlib's own rule exactly (its `point_in_path_impl`: a crossing counts when `(y0 >= py) != (y1 >= py)`, and the x test is
the cross-product form), so points that sit exactly on an outline get the same answer as before, not only the easy ones.

    contains_points(poly, pts)      any points; memory stays bounded however big the outline is
    contains_grid(poly, us, vs)     the same for the grid us x vs, in time ~ (edges + grid points), not their product:
                                    about 50x faster than matplotlib on a 700 x 700 grid against a 1,000-edge outline
"""
from __future__ import annotations

import numpy as np

__all__ = ["contains_points", "contains_grid"]


def _toggle(x0, y0, x1, y1, qx, qy):
    """Does the edge (x0,y0)-(x1,y1) flip the parity of a point at (qx,qy)? matplotlib's rule, element-wise."""
    yflag1 = y1 >= qy
    cross = (y0 >= qy) != yflag1
    a = ((y1 - qy) * (x0 - x1)) >= ((x1 - qx) * (y0 - y1))
    return cross & (a == yflag1)


def contains_points(poly, pts, budget: int = 2_000_000):
    """True where a point lies inside `poly` (even-odd rule; the polygon is closed implicitly). `budget` caps the size of the
    temporary arrays (points x edges), so a face with thousands of edges cannot run a small machine out of memory."""
    P = np.asarray(poly, float).reshape(-1, 2)
    Q = np.asarray(pts, float).reshape(-1, 2)
    out = np.zeros(len(Q), bool)
    if len(P) < 3 or not len(Q):
        return out
    x0, y0 = P[:, 0], P[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    step = max(1, budget // len(P))
    for s in range(0, len(Q), step):
        qx, qy = Q[s:s + step, 0:1], Q[s:s + step, 1:2]
        out[s:s + step] = np.count_nonzero(_toggle(x0, y0, x1, y1, qx, qy), axis=1) & 1
    return out


def contains_grid(poly, us, vs):
    """`contains_points(poly, grid)` for the grid of all (us[i], vs[j]), as an array of shape (len(us), len(vs)).
    `us` runs along the polygon's x, `vs` along its y; each must be sorted (either way round)."""
    P = np.asarray(poly, float).reshape(-1, 2)
    us = np.asarray(us, float)
    vs = np.asarray(vs, float)
    nu, nv = len(us), len(vs)
    if len(P) < 3 or not nu or not nv:
        return np.zeros((nu, nv), bool)
    flip_u = nu > 1 and us[0] > us[-1]
    flip_v = nv > 1 and vs[0] > vs[-1]
    if flip_u:
        us = us[::-1]
    if flip_v:
        vs = vs[::-1]
    x0, y0 = P[:, 0], P[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    # An edge counts for the rows with min(y) < v <= max(y) (matplotlib's "(y0 >= v) != (y1 >= v)").
    j0 = np.searchsorted(vs, np.minimum(y0, y1), side="right")
    j1 = np.searchsorted(vs, np.maximum(y0, y1), side="right")
    n = np.maximum(j1 - j0, 0)
    total = int(n.sum())
    counts = np.zeros((nv, nu + 1), np.int64)
    if total:
        e = np.repeat(np.arange(len(P)), n)                              # which edge, once per row it crosses
        j = np.arange(total) - np.repeat(np.cumsum(n) - n, n) + np.repeat(j0, n)
        ex0, ey0, ex1, ey1, ty = x0[e], y0[e], x1[e], y1[e], vs[j]
        # the points an edge flips are always a prefix of the row (the test is monotone in x): find where it stops
        lo = np.zeros(total, np.int64)
        hi = np.full(total, nu, np.int64)
        for _ in range(max(1, int(nu).bit_length()) + 1):
            live = lo < hi
            if not live.any():
                break
            mid = (lo + hi) >> 1
            flips = _toggle(ex0, ey0, ex1, ey1, us[np.minimum(mid, nu - 1)], ty)
            lo = np.where(live & flips, mid + 1, lo)
            hi = np.where(live & ~flips, mid, hi)
        counts += np.bincount(j * (nu + 1) + lo, minlength=nv * (nu + 1)).reshape(nv, nu + 1)
    # point i of row j is flipped by every crossing whose prefix is longer than i
    parity = (np.cumsum(counts[:, ::-1], axis=1)[:, ::-1][:, 1:] & 1).astype(bool)     # (nv, nu)
    res = parity.T
    if flip_u:
        res = res[::-1]
    if flip_v:
        res = res[:, ::-1]
    return np.ascontiguousarray(res)
