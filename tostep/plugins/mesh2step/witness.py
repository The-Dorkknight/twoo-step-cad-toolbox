# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
witness — cylinders found from sections (0.11.5, TODO C1; docs/research/CYLINDER_WITNESS.md).

Classic's flat-face search runs before its cylinder search. On a CAD mesh of a hole the wall facets are long thin
strips, each exactly flat, so the flat search took most of them one by one as planes and the rest became NURBS:
a 64-segment through-hole came out as 33 planes and 19 NURBS faces (the research note saw 35 NURBS). A section
across the hole is a ring of points on one circle, whatever the facet layout, so it is a witness that does not
depend on mesh density (research rank 5).

    1. three sections across each of x, y, z (at a quarter, half and three quarters of the extent);
    2. each section loop, or each curved run of a loop between corners and real straight lines, is tested with
       profile2d._round_fit (corners AND chord middles on one circle: an octagon or a D-shape is refused);
    3. the facets lying on that cylinder (every corner within the tolerance of it, facet square to its axis,
       facing along the radius) are claimed before the flat-face search, as the lathe-first rung already does,
       so the existing primitive fit makes them one cylinder face.

Only for meshes not treated as a scan; switch: `cyl_witness` (on), TOSTEP_CYL_WITNESS=0.
"""
from __future__ import annotations

import math
import os
import time

import numpy as np

FRACS = (0.25, 0.5, 0.75)
MIN_ARC_DEG = 60.0          # a curved run must turn at least this much to count
FULL_RING_DEG = float(os.environ.get('TOSTEP_WITNESS_RING', '200'))   # (0.11.8) the facets must cover this much of the circle (a hole or boss,
                             # not a rounded corner: those blend into flat walls and Classic's own fit does them cleanly)
MIN_FACETS = 6
BAND_FACETS = 3          # a cylinder's band is at least this many facet-widths tall
WALL_SIN = math.sin(math.radians(2.0))


def _loops(m, k, h):
    """Section loops of mesh m at height h along axis k, as (N, 2) arrays in the (u, v) plane, closed (no repeat)."""
    o = np.zeros(3)
    o[k] = h
    n = np.zeros(3)
    n[k] = 1.0
    try:
        sec = m.section(plane_origin=o, plane_normal=n)
    except Exception:  # noqa
        return []
    if sec is None:
        return []
    u, v = [i for i in range(3) if i != k]
    out = []
    for d in sec.discrete:
        d = np.asarray(d)
        if len(d) < 5:
            continue
        if np.linalg.norm(d[0] - d[-1]) <= 1e-9 * max(1.0, float(np.abs(d).max())):
            d = d[:-1]
        out.append(d[:, [u, v]])
    return out


def _arcs(loop, tol):
    """Circles (centre (2,), radius) witnessed by this loop: the whole loop if round, else its curved runs."""
    from tostep.plugins.mesh2step import profile2d as p2
    loop = p2._clean_loop(loop)
    if len(loop) < 5:
        return []
    rf = p2._round_fit(loop, tol, closed=True)
    if rf is not None:
        return [rf]
    try:
        pieces, _ = p2._segment_loop(loop, tol)
    except Exception:  # noqa
        return []
    n = len(loop)
    got = []
    for s0, e, is_line in pieces:
        if is_line or e - s0 < 5:
            continue
        pts = loop[np.arange(s0, e + 1) % n]
        rf = p2._round_fit(pts, tol, closed=False)
        if rf is None:
            continue
        c, r = rf
        a = np.unwrap(np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0]))
        if abs(a[-1] - a[0]) >= math.radians(MIN_ARC_DEG):
            got.append(rf)
    return got


END_SHARP = 0.8         # share of a cylinder's end edges that must be sharp (a wall that blends into a round at an
                        # end is left alone: Classic's face builder could not join the two, knob 69 -> 1021 faces)


def _ends_sharp(ctx, ids, k, crease):
    """Do the witnessed facets end at sharp edges where they stop along the axis?  The edges along the axis (where a
    fillet meets its flat faces tangentially) do not count."""
    inside = np.zeros(ctx.nF, bool)
    inside[ids] = True
    a, b = ctx.adj[:, 0], ctx.adj[:, 1]
    cut = inside[a] ^ inside[b]
    if not cut.any():
        return True                                    # a closed band (a whole cylinder with no ends): fine
    e = ctx.adj_edges[cut]
    d = ctx.V[e[:, 1]] - ctx.V[e[:, 0]]
    ln = np.linalg.norm(d, axis=1)
    end = np.abs(d[:, k]) < 0.5 * np.maximum(ln, 1e-12)           # across the axis, not along it
    if not end.any():
        return True
    ang = ctx.adj_angles()[cut][end]
    w = ln[end]
    return float(w[ang >= crease].sum()) >= END_SHARP * float(w.sum())


def find(ctx, tol, log=None, crease=30.0):
    """Witnessed cylinders and the facets on them: (claimed mask, [(axis k, centre 3D, radius, n facets)])."""
    m = ctx.m
    V, F, N, C = ctx.V, ctx.F, ctx.N, ctx.C
    lo, hi = V.min(0), V.max(0)
    claimed = np.zeros(ctx.nF, bool)
    wid = -np.ones(ctx.nF, np.int64)      # which witnessed cylinder each facet is on (-1: none)
    found = []
    for k in range(3):
        u, v = [i for i in range(3) if i != k]
        wall = np.abs(N[:, k]) <= WALL_SIN
        if not wall.any():
            continue
        seen = []
        for fr in FRACS:
            h = lo[k] + fr * (hi[k] - lo[k])
            for loop in _loops(m, k, h):
                for c2, r in _arcs(loop, tol):
                    if any(np.linalg.norm(c2 - c0) <= tol and abs(r - r0) <= tol for c0, r0 in seen):
                        continue
                    seen.append((c2, r))
                    # facets on this cylinder: corners within tol of it, square to its axis, facing along the radius
                    cand = np.flatnonzero(wall & ~claimed)
                    if not len(cand):
                        continue
                    P = V[F[cand]][:, :, [u, v]] - c2
                    dist = np.linalg.norm(P, axis=2)
                    on = (np.abs(dist - r) <= tol).all(axis=1)
                    rad = (C[cand][:, [u, v]] - c2)
                    rad /= np.maximum(np.linalg.norm(rad, axis=1), 1e-12)[:, None]
                    on &= np.abs((N[cand][:, [u, v]] * rad).sum(1)) >= 0.9
                    ids = cand[on]
                    if len(ids) < MIN_FACETS:
                        continue
                    # a sphere, a torus (a revolved round) or any doubly curved surface also has a band of facets
                    # within tol of this circle, square to the axis.  Two checks that a real cylinder passes:
                    # the band is taller than such a band can be on a sphere of this radius, 4*sqrt(r*tol) (the
                    # fitted radius may sit anywhere in the +-tol band), and it is several facets tall compared
                    # with how wide a facet is around the circle - on a doubly curved surface the band is about
                    # one facet tall, because the facets tilt out of the wall test beyond it
                    span = float(np.ptp(V[F[ids]][:, :, k]))
                    ang = np.arctan2(P[on][:, :, 1], P[on][:, :, 0])
                    ang = np.abs(ang - ang[:, :1])
                    ang = np.minimum(ang, 2 * np.pi - ang).max(1)
                    chord = float(np.median(ang)) * r
                    # and the facets must cover a fair part of the arc the section found, not a sliver of it
                    # (a row of tiny facets along an edge can sit on another surface's circle)
                    allang = np.arctan2(P[on][:, :, 1], P[on][:, :, 0]).ravel()
                    bins = np.unique(np.floor((allang + np.pi) / np.radians(5)).astype(int))
                    cover = 5.0 * len(bins)
                    if span <= 4.0 * np.sqrt(r * tol) or span < BAND_FACETS * chord or cover < 0.75 * MIN_ARC_DEG or cover < FULL_RING_DEG:
                        if log is not None and os.environ.get("TOSTEP_WITNESS_VERBOSE") == "1":
                            log(f"    not a cylinder: r {r:.3g} along {'xyz'[k]}, band {span:.3g} tall, facets "
                                f"{chord:.3g} wide, covering {cover:.0f} deg")
                        continue
                    if not _ends_sharp(ctx, ids, k, crease):
                        if log is not None and os.environ.get("TOSTEP_WITNESS_VERBOSE") == "1":
                            log(f"    left alone: r {r:.3g} along {'xyz'[k]} runs smoothly into the next surface "
                                f"at an end")
                        continue
                    claimed[ids] = True
                    wid[ids] = len(found)
                    c3 = np.zeros(3)
                    c3[u], c3[v], c3[k] = c2[0], c2[1], h
                    found.append((k, c3, float(r), int(len(ids))))
    ctx.witness_id = wid
    return claimed, found


def claim(ctx, prm, tol, log):
    """Classic's hook: claim witnessed cylinder facets before the flat-face search. Returns the number found."""
    if not getattr(prm, "cyl_witness", True) or os.environ.get("TOSTEP_CYL_WITNESS", "1") == "0":
        return 0
    if not getattr(prm, "fit_primitives", True) or ctx.m.metadata.get("scan_noisy"):
        return 0
    t = time.time()
    try:
        mask, found = find(ctx, tol, log, crease=float(getattr(prm, 'crease_angle', 30.0) or 30.0))
    except Exception as e:  # noqa  (a hint, never a reason to stop)
        log(f"  cylinder witness skipped ({e.__class__.__name__})")
        return 0
    if not found:
        return 0
    old = getattr(ctx, "claimed", None)
    ctx.claimed = mask if old is None else (old | mask)
    log(f"  {len(found)} round wall(s) witnessed by sections ("
        + ", ".join(f"r {r:.3g} along {'xyz'[k]}" for k, _, r, _ in found[:5]) + (" …" if len(found) > 5 else "")
        + f"): their {int(mask.sum())} facets kept for the cylinder fit, not the flat-face search "
          f"({time.time() - t:.2f} s)")
    return len(found)
