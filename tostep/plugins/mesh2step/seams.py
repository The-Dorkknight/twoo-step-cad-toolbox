# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
seams — shallow seam lines on a scan (0.11.4).

A moulded part made of two half-shells has a parting seam: a long, shallow crease along the part. On the author's S99
soldering-iron grip there are two, on opposite sides (about -100 and +105 degrees round the grip), along its whole
length. They bend 4 to 25 degrees, mostly below the sharp-edge angle (about 21 degrees for that mesh), so the converter
did not treat them as edges; but they are too sharp for one smooth patch to drape over within tolerance, so the fitter
split patch after patch across them until they were too small to fit, and the whole grip (2,814 triangles, a ring
round the part) stayed as triangles.

On the scan a seam is not one line of edges but a **band** 0.5 to 1.4 mm wide (several triangles across: the bend is
shared between neighbouring rows), so tracing single edges (Canny-style hysteresis, the first try) found only dashes
under 4 mm. The method here is ridge tracing:

1. each edge scores how much more it bends than the edges parallel to it a little to either side (ridge score; against
   all the edges round it, every lengthwise edge of a thin cylinder would score); each vertex sums its edges' scores;
2. vertices scoring at least LOW_SCORE form bands (joined along mesh edges); a band must hold a vertex scoring at least
   HIGH_SCORE, be long (the larger of 50 typical edges and 2 % of the part) and thin across and through the surface
   (principal axes, 10-90 % spreads), so a patch of scan noise, a curved area or a thin part's tip does not count;
3. one cut line is run down each band: the shortest path between its two far ends along mesh edges, where an edge costs
   its length divided by (1 + its ridge score), so the line follows the crest of the seam.

The cut lines are treated as real edges: patches stop at them (classic: guesstimate reduction, smooth components).
On CAD meshes too (24 November 2026): a coarse CAD cylinder's facet rows look like ridges, but each runs between two
exactly flat facets, so an edge whose parallel neighbours are flat to FLAT degrees is a facet edge, not a seam. Checked on
plain cylinders of 24 to 360 facets round (subdivided or not), spheres, a box and the golden knob (no seams), and a clean
CAD tube with a 0.08 mm parting ridge (found).
"""
from __future__ import annotations

import numpy as np

LOW = 3.0           # deg: edges bent less than this score nothing
LOW_SCORE = 4.0     # a band vertex: its edges' ridge scores add up to this (degrees above their parallel neighbours)
HIGH_SCORE = 12.0   # a band must hold at least one vertex this strong
FLAT = 0.005        # deg: parallel neighbours this flat (exactly flat facets: a subdivided coarse cylinder, about 1e-6) mean a facet edge, not a seam; a real ridge on a clean CAD tube has flanks bent about 0.02, so 0.5 and 0.05 threw it out
NEAR = 4.0          # typical edges: how far beside an edge its parallel neighbours are looked for
THIN = 0.15         # a band's width (10-90 %) is at most this share of its length ...
MAX_WIDTH_EDGES = 20.0   # ... and at most this many typical edges (S99: about 3 mm; its seams are 0.5 to 1.4 mm wide)
MAX_THICK_EDGES = 10.0   # and its thickness, through the surface, at most this many typical edges
MIN_EDGES = 50.0    # a seam is at least this many typical edges long (30 let a 6 mm noise line through)
SIDE = 8.0          # typical edges: two lines closer than this, side by side, are one seam
END_SHARE = 0.03    # the cut line runs between the vertices in the last 3 % of the band's length at each end


def shared_edges(F, adj):
    """The two vertices each pair of adjacent faces shares (len(adj) x 2; -1 where there are not exactly two)."""
    A, B = F[adj[:, 0]], F[adj[:, 1]]
    inb = (A[:, :, None] == B[:, None, :]).any(axis=2)
    out = np.full((len(adj), 2), -1, np.int64)
    ok = inb.sum(1) == 2
    idx = np.argsort(~inb, axis=1, kind="stable")[:, :2]
    out[ok] = np.take_along_axis(A, idx, axis=1)[ok]
    return out


def detect(V, F, adj, ang, crease, diag=None, log=None):
    """Bool mask over `adj`: the edges on the cut lines of shallow seams (only edges bent less than `crease`; those
    bent more are edges already)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    V = np.asarray(V, float)
    E = shared_edges(np.asarray(F), np.asarray(adj))
    good = E[:, 0] >= 0
    seam = np.zeros(len(adj), bool)
    if good.sum() < 50:
        return seam
    nV = len(V)
    gi = np.flatnonzero(good)
    a, b = E[gi, 0], E[gi, 1]
    ag = np.asarray(ang, float)[gi]
    el = np.linalg.norm(V[b] - V[a], axis=1)
    med = float(np.median(el))
    if diag is None:
        diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    # 1. ridge score of each edge: its bend above the median bend of the edges PARALLEL to it beside it (within
    # NEAR typical edges, but not along its own line). Against all the edges round it instead, every lengthwise edge
    # of a thin cylinder (S99's tip) scored as a ridge, because the round-the-part edges beside it hardly bend
    from scipy.spatial import cKDTree
    mid = 0.5 * (V[a] + V[b])
    dirs = (V[b] - V[a]) / np.maximum(el, 1e-12)[:, None]
    score = np.zeros(len(gi))
    cand = np.flatnonzero((ag >= LOW) & (ag < crease))
    if len(cand):
        tree = cKDTree(mid)
        for i, lst in zip(cand, tree.query_ball_point(mid[cand], NEAR * med)):
            lst = np.asarray(lst)
            par = lst[np.abs(dirs[lst] @ dirs[i]) > 0.8]
            if len(par):
                off = np.linalg.norm(np.cross(mid[par] - mid[i], dirs[i]), axis=1)
                par = par[off > 1.2 * med]
            if len(par) >= 3:
                side = float(np.median(ag[par]))
                if side >= FLAT:         # flat on both sides: the edge between two facets of a coarse curved
                    score[i] = max(0.0, ag[i] - side)      # surface (a CAD cylinder's facet rows), not a seam
    vs = np.bincount(np.r_[a, b], weights=np.r_[score, score], minlength=nV)
    # 2. bands: strong vertices joined along mesh edges
    band_v = vs >= LOW_SCORE
    link = band_v[a] & band_v[b]
    G = coo_matrix((np.ones(link.sum()), (a[link], b[link])), shape=(nV, nV))
    _, comp = connected_components(G, directed=False)
    min_len = max(MIN_EDGES * med, 0.02 * diag)
    cost = el / (1.0 + score)
    W = coo_matrix((np.r_[cost, cost], (np.r_[a, b], np.r_[b, a])), shape=(nV, nV)).tocsr()
    Wlen = coo_matrix((np.r_[el, el], (np.r_[a, b], np.r_[b, a])), shape=(nV, nV)).tocsr()
    sharp_v = np.zeros(nV, bool)
    sh = ag >= crease
    sharp_v[a[sh]] = True
    sharp_v[b[sh]] = True
    eid = {}
    for k, x, y in zip(gi, a, b):
        eid[(min(x, y), max(x, y))] = k
    lines, total = 0, 0.0
    found = []
    labels = comp[band_v]
    for c in np.unique(labels):
        vids = np.flatnonzero(band_v & (comp == c))
        if len(vids) < 10 or vs[vids].max() < HIGH_SCORE:
            continue
        P = V[vids]
        ctr = P.mean(0)
        _, sv, vt = np.linalg.svd(P - ctr, full_matrices=False)
        if len(vt) < 3:
            continue
        # the band's core: a button or a step beside a seam joins the band and makes it look wide, so keep the
        # vertices near the band's middle line (its principal axis) and look again (S99's -105 degree seam)
        for _ in range(2):
            off = np.linalg.norm((P - ctr) - np.outer((P - ctr) @ vt[0], vt[0]), axis=1)
            core = off <= max(MAX_WIDTH_EDGES * med / 2.0, 2.0 * float(np.median(off)))
            if core.all() or core.sum() < 10:
                break
            vids, P = vids[core], P[core]
            ctr = P.mean(0)
            _, sv, vt = np.linalg.svd(P - ctr, full_matrices=False)
        t = (P - ctr) @ vt[0]
        length = float(t.max() - t.min())
        if length < min_len:
            continue
        # thin across and through (a seam lies along the surface; a patch wrapped round a thin part is as thick as
        # the part), measured between the 10th and 90th percentiles so a button beside the seam does not count
        w1 = float(np.subtract(*np.percentile((P - ctr) @ vt[1], [90, 10])))
        w2 = float(np.subtract(*np.percentile((P - ctr) @ vt[2], [90, 10])))
        if w1 > min(THIN * length, MAX_WIDTH_EDGES * med) or w2 > MAX_THICK_EDGES * med:
            continue
        # 3. the cut line: crest-following shortest path between the strongest vertices at the two far ends
        lo = vids[t <= t.min() + END_SHARE * length]
        hi = vids[t >= t.max() - END_SHARE * length]
        s0, s1 = int(lo[np.argmax(vs[lo])]), int(hi[np.argmax(vs[hi])])
        dist, pred = dijkstra(W, indices=s0, return_predecessors=True, limit=4.0 * length)
        if not np.isfinite(dist[s1]):
            continue
        v, path = s1, []
        while v != s0 and v >= 0:
            u = int(pred[v])
            if u < 0:
                break
            path.append(eid.get((min(u, v), max(u, v))))
            v = u
        path = [k for k in path if k is not None]
        # the line must stay on the band (it is the band's crest, not a detour round it)
        on = sum(1 for k in path if band_v[E[k, 0]] or band_v[E[k, 1]])
        if not path or on < 0.7 * len(path):
            continue
        # run each end on to the nearest real edge ahead of it (a step, a cut), within a fifth of the line's
        # length, so the seam ends on an edge and can split the surface it crosses (two seams split a grip into its
        # two half-shells); a line ending in the open would neither split anything nor survive the reduction
        axis = V[s1] - V[s0]
        axis /= max(float(np.linalg.norm(axis)), 1e-12)
        for end, sign in ((s0, -1.0), (s1, 1.0)):
            d2, pr2 = dijkstra(Wlen, indices=end, return_predecessors=True, limit=0.2 * length)
            ahead = np.flatnonzero(np.isfinite(d2) & sharp_v)
            if not len(ahead):
                continue
            ahead = ahead[((V[ahead] - V[end]) @ axis) * sign > 0.5 * d2[ahead]]
            if not len(ahead):
                continue
            v = int(ahead[np.argmin(d2[ahead])])
            while v != end and v >= 0:
                u = int(pr2[v])
                if u < 0:
                    break
                k = eid.get((min(u, v), max(u, v)))
                if k is not None:
                    path.append(k)
                v = u
        found.append((float(score[np.isin(gi, path)].sum()) if len(path) else 0.0, length, path))
    # 4. one line per seam: where two lines run side by side within SIDE typical edges for a good part of the
    # weaker one, only the stronger is kept (S99's body: the parting line came out twice in places, about a
    # millimetre apart, and the strip between them could not be fitted)
    from scipy.spatial import cKDTree as _T
    found.sort(key=lambda x: -x[0])
    kept_pts = []
    for strength, length, path in found:
        pts = 0.5 * (V[E[path, 0]] + V[E[path, 1]])
        if any(float(np.mean(_T(kp).query(pts)[0] <= SIDE * med)) > 0.3 for kp in kept_pts):
            continue
        kept_pts.append(pts)
        for k in path:
            if ang[k] < crease:
                seam[k] = True
        lines += 1
        total += length
    if log and lines:
        log(f"Seam lines: {lines} shallow seam(s) found, {total:.0f} mm in all, kept as edges so patches stop at them "
            f"(creases bent {LOW:.0f} to {crease:.0f} degrees, standing out from the surface round them)")
    return seam
