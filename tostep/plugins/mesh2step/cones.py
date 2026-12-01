# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
cones — EXPERIMENTAL cone recognition (0.11.8; docs/research/CONE_RECOGNITION.md).

Classic has no cone among its primitives, and the lathe finder in rough.py can't see a cone on a coarse CAD mesh
(one band of long triangles: too few profile points, and the axis estimate degenerates; OUTSTANDING_FIXES.md). So a
countersink came out as 96 flat strips, a 45° chamfer as sphere faces, a frustum as 96 triangles and a cone 1.9 %
light. This module finds them the way a person would, without depending on mesh density:

    1. along each of x, y, z: facets that are neither walls nor flats, grouped into connected bands whose normals
       make the same angle with that axis (within 0.5°). A cone's facets all do; a sphere's or a torus's change
       from row to row, and a torus row that happens to be constant is refused by step 4;
    2. the band's axis line: each facet's normal, seen from along the axis, points straight at it (least squares);
    3. every corner's distance from that line against its height: a cone is a straight line, radius = a + b·height,
       every corner within the tolerance of it, going (nearly) all the way round (300°+: partial bands are left to
       Classic, which fits them inside the tolerance already);
    4. the band must end at sharp edges (a chamfer or countersink does; a band of a smooth round does not:
       the cylinder witness's lesson from the knob);
    5. rough._claim checks every facet (corners, middles, facing) and rough._simplify turns the straight profile
       into an exact cone (Geom_ConicalSurface). A cone that runs to its tip stays a lathe surface of that line.

The facets are claimed before the flat-face search (a countersink's strips are each exactly flat) and handed to the
builder as a known lathe shape. Opt-in: setting `cone_mode` = "experimental" (the web page asks when it finds one).
"""
from __future__ import annotations

import math
import os
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

MODES = ("ask", "classic", "experimental")
MIN_FACETS = 6
MIN_ARC_DEG = 300.0      # full rings only (countersinks, chamfered holes and shafts, cones). Partial bands on
                          # the overhang test (2 mm arcs on the numerals) were split off faces Classic already fitted: 227 -> 239
SAME_DEG = 0.5            # facets of one cone band face within this angle of each other, against the axis
WALL = 0.02               # |n·axis| below this: a wall (the cylinder witness's job)
FLAT = 0.995              # above this: a flat
MIN_SLOPE = math.tan(math.radians(1.0))   # radius changing slower than this with height: a cylinder, not a cone
MAX_TRIANGLES = 400_000   # the page's quick check stops here (CAD-sized meshes only)


def _bands(ctx, k, skip):
    """Connected groups of facets whose normals make one angle with axis k."""
    nk = ctx.N[:, k]
    cand = (np.abs(nk) > WALL) & (np.abs(nk) < FLAT) & ~skip
    if cand.sum() < MIN_FACETS:
        return []
    ang = np.degrees(np.arcsin(np.clip(nk, -1.0, 1.0)))
    a, b = ctx.adj[:, 0], ctx.adj[:, 1]
    same = cand[a] & cand[b] & (np.abs(ang[a] - ang[b]) <= SAME_DEG)
    g = coo_matrix((np.ones(int(same.sum())), (a[same], b[same])), shape=(ctx.nF, ctx.nF))
    _, lab = connected_components(g, directed=False)
    ids = np.flatnonzero(cand)
    out = []
    for comp in np.unique(lab[ids]):
        f = ids[lab[ids] == comp]
        if len(f) >= MIN_FACETS:
            out.append(f)
    return out


def _frame(axis):
    a = np.asarray(axis, float)
    t = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(a, t); e1 /= np.linalg.norm(e1)
    return e1, np.cross(a, e1)


def _fit(ctx, ids, axis, tol):
    """(centre across the axis as (x, y) in its frame, a, b, h0, h1, coverage) when the band is a cone about `axis`
    (a unit vector), else None. Radius = a + b * height."""
    e1, e2 = _frame(axis)
    N = ctx.N[ids]
    n2 = np.c_[N @ e1, N @ e2]
    ln = np.linalg.norm(n2, axis=1)
    if (ln < 1e-6).any():
        return None
    n2 = n2 / ln[:, None]
    C = ctx.C[ids]
    p2 = np.c_[C @ e1, C @ e2]
    perp = np.c_[-n2[:, 1], n2[:, 0]]                 # each normal line: perp . c = perp . p
    rhs = (perp * p2).sum(1)
    if np.linalg.matrix_rank(perp.T @ perp) < 2:
        return None                                   # all normals parallel: a flat ramp, not a cone
    c2, *_ = np.linalg.lstsq(perp, rhs, rcond=None)
    P = ctx.V[ctx.F[ids]].reshape(-1, 3)
    d2 = np.c_[P @ e1, P @ e2] - c2
    r = np.linalg.norm(d2, axis=1)
    h = P @ np.asarray(axis, float)
    M = np.c_[np.ones_like(h), h]
    (a, b), *_ = np.linalg.lstsq(M, r, rcond=None)
    if abs(b) < MIN_SLOPE:
        return None
    off = np.abs(r - (a + b * h)) / math.sqrt(1.0 + b * b)    # distance across the cone's own line
    if off.max() > tol:
        return None
    angs = np.arctan2(d2[:, 1], d2[:, 0])
    cover = 5.0 * len(np.unique(np.floor((angs + np.pi) / math.radians(5.0)).astype(int)))
    if cover < MIN_ARC_DEG:
        return None
    return c2, float(a), float(b), float(h.min()), float(h.max()), cover


def _ends_sharp(ctx, ids, axis, crease):
    """Do the band's facets end at sharp edges where they stop along the axis? (Edges running along the axis, where a
    cone meets its neighbour tangentially, do not count.) Same rule as witness._ends_sharp, for any axis."""
    inside = np.zeros(ctx.nF, bool)
    inside[ids] = True
    a, b = ctx.adj[:, 0], ctx.adj[:, 1]
    cut = inside[a] ^ inside[b]
    if not cut.any():
        return True
    e = ctx.adj_edges[cut]
    d = ctx.V[e[:, 1]] - ctx.V[e[:, 0]]
    ln = np.linalg.norm(d, axis=1)
    end = np.abs(d @ np.asarray(axis, float)) < 0.5 * np.maximum(ln, 1e-12)
    if not end.any():
        return True
    ang = ctx.adj_angles()[cut][end]
    w = ln[end]
    return float(w[ang >= crease].sum()) >= 0.8 * float(w.sum())


def _tilted_bands(ctx, skip, crease):
    """Experimental: [(facet ids, unit axis)] for smooth facet groups whose normals all make one angle with a common
    axis in no main direction. Groups are connected facets meeting at gentle edges (under 12 degrees) that are
    not flat; the axis is the direction the normals vary least along (smallest principal component of the normals)."""
    nrm = ctx.N
    a, b = ctx.adj[:, 0], ctx.adj[:, 1]
    ang = ctx.adj_angles()
    ok = ~skip[a] & ~skip[b] & (ang < 12.0)
    g = coo_matrix((np.ones(int(ok.sum())), (a[ok], b[ok])), shape=(ctx.nF, ctx.nF))
    nc, lab = connected_components(g, directed=False)
    out = []
    counts = np.bincount(lab, minlength=nc)
    for comp in np.flatnonzero(counts >= MIN_FACETS):
        ids = np.flatnonzero(lab == comp)
        if skip[ids].any():
            continue
        Nn = nrm[ids]
        mu = Nn.mean(0)
        cov = (Nn - mu).T @ (Nn - mu) / len(ids)
        w, v = np.linalg.eigh(cov)
        if w[2] < 1e-4:                               # normals barely vary: a flat or a very gentle surface
            continue
        axis = v[:, 0]
        if np.sqrt(max(w[0], 0.0)) > math.sin(math.radians(SAME_DEG)):
            continue                                  # normals do not share one angle with any axis (sphere, torus, blob)
        if np.sqrt(w[1]) < 0.05:                      # only one direction of variation: a cylinder-like ramp, not a ring
            continue
        k = int(np.argmax(np.abs(axis)))
        if abs(axis[k]) > 0.9995:                     # a main axis: found by the plain search already
            continue
        cn = float(np.abs(Nn @ axis).mean())
        if cn < 0.02 or cn > 0.995:                   # a wall (cylinder) or a flat: not a cone
            continue
        out.append((ids, axis if axis[k] > 0 else -axis))
    return out


def find(ctx, tol, crease=30.0, log=None, quick=False, tilted=True):
    """[(facet ids, lathe primitive, description)] for every cone found. quick=True: only count (the page's
    question), skipping the exact-face checks."""
    from tostep.plugins.mesh2step import rough
    verbose = log is not None and os.environ.get("TOSTEP_CONE_VERBOSE") == "1"
    skip = np.zeros(ctx.nF, bool)
    old = getattr(ctx, "claimed", None)
    if old is not None:
        skip |= old
    found = []

    def take(ids, axis, label):
        got = _fit(ctx, ids, axis, tol)
        if got is None:
            return
        c2, a, b, h0, h1, cover = got
        if not _ends_sharp(ctx, ids, axis, crease):
            if verbose:
                log(f"    not a cone: the band along {label} runs smoothly into the next surface")
            return
        incl = 2.0 * math.degrees(math.atan(abs(b)))        # included angle, as CAD gives countersinks
        desc = f"{incl:.0f}° along {label}, r {a + b * h0:.3g}–{a + b * h1:.3g} mm"
        if quick:
            found.append((ids, None, desc))
            skip[ids] = True
            return
        e1, e2 = _frame(axis)
        p0 = c2[0] * e1 + c2[1] * e2
        span = h1 - h0
        pad = 0.03 * span + 2.0 * tol
        ha, hb = h0 - pad, h1 + pad
        ra, rb = a + b * ha, a + b * hb
        if min(ra, rb) <= 0.0:                    # runs to its tip: stop the line at the tip
            ht = -a / b
            if ra <= 0.0:
                ha, ra = ht, 0.0
            else:
                hb, rb = ht, 0.0
        prim = ("rev", p0, np.asarray(axis, float), rough._exact_profile("line", (ra, ha), (rb, hb)), True)
        chk = rough._claim(ctx, ids, prim, tol, np.ones(len(ids), bool), min(MIN_FACETS, len(ids)), None)
        if chk is None:
            if verbose:
                log(f"    not a cone: facets along {label} miss the fitted cone ({desc})")
            return
        ok, prim = chk
        faces = ids[ok]
        if len(faces) < 0.9 * len(ids):
            return
        prim = rough._simplify(ctx, faces, prim, tol)
        found.append((faces, prim, desc))
        skip[faces] = True

    for k in range(3):
        axis = np.zeros(3); axis[k] = 1.0
        for ids in _bands(ctx, k, skip):
            take(ids, axis, "xyz"[k])
    if tilted:
        for ids, axis in _tilted_bands(ctx, skip, crease):
            take(ids, axis, "(" + ", ".join(f"{x:.2f}" for x in axis) + ")")
    return found


def detect(mesh, tol=0.0):
    """The page's quick question: how many cones does this mesh have? ([descriptions]); never raises."""
    try:
        if len(mesh.faces) > MAX_TRIANGLES:
            return []
        from tostep.plugins.mesh2step import classic
        ctx = classic.MeshCtx(mesh)
        tol = tol if tol > 0 else max(0.01, 5e-4 * ctx.diag)
        return [d for _, _, d in find(ctx, tol, quick=True)]
    except Exception:  # noqa  (a question is an extra)
        return []


def claim(ctx, prm, tol, log):
    """Classic's hook (cone_mode = experimental): claim cone facets before the flat-face search and remember their
    shapes for the builder (ctx.known_cones). Returns the number found."""
    mode = getattr(prm, "cone_mode", "classic")
    if mode != "experimental" or not getattr(prm, "fit_primitives", True) or ctx.m.metadata.get("scan_noisy"):
        return 0
    t = time.time()
    try:
        found = find(ctx, tol, float(getattr(prm, "crease_angle", 30.0) or 30.0), log)
    except Exception as e:  # noqa  (an extra: never a reason to stop the conversion)
        log(f"  cone recognition skipped ({e.__class__.__name__}: {e})")
        return 0
    if not found:
        log("  cone recognition (EXPERIMENTAL): no cones found")
        return 0
    mask = np.zeros(ctx.nF, bool)
    for f, _, _ in found:
        mask[f] = True
    old = getattr(ctx, "claimed", None)
    ctx.claimed = mask if old is None else (old | mask)
    ctx.known_cones = [(f, p) for f, p, _ in found]
    exact = sum(1 for _, p, _ in found if p[3].analytic and p[3].analytic[0] == "cone")
    log(f"  cone recognition (EXPERIMENTAL): {len(found)} cone(s) ("
        + "; ".join(d for _, _, d in found[:4]) + (" …" if len(found) > 4 else "")
        + f"), {int(mask.sum())} facets, {exact} as exact cones, {time.time() - t:.2f} s")
    return len(found)
