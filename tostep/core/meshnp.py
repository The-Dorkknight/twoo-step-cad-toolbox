# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
meshnp — small NumPy-only mesh helpers (0.11.5, TODO batch A; research: docs/research/LESSONS_FROM_UNSLICE.md).

Why: building a second `trimesh.Trimesh` of a huge mesh only to ask "is it closed?", "what is its volume?" or to
write it as an STL costs its caches (edges, adjacency, normals) on top of the arrays; Unslice went from 6.2 GB to
2.0 GB peak by doing these three things on plain arrays. And pyfqmr leaves a few doubled faces and coincident
vertices behind on rough meshes; trimesh's `process=True` merge then opens the surface. Everything here works on
(V float array n x 3, F int array m x 3) and never builds a Trimesh.

    weld_f32(V, F)          join vertices that are one spot in single precision (as every STL reader sees them)
    clean_reduced(v, f)     what pyfqmr leaves -> closed where it can be: no merge, doubled faces dropped (both
                            copies), float32 join, degenerate and unused removed
    closed(V, F)            every edge used exactly twice, once each way (on float32-joined positions)
    volume(V, F)            signed volume (divergence theorem), float64 sums
    write_stl(path, V, F)   binary STL straight from the arrays
    stl_closed(V, F)        "closed" as a reader of the written STL will see it (round trip through float32)
    silent(log, what, n)    one log line before a native step that gives no progress
"""
from __future__ import annotations

import os
import time

import numpy as np

# ------------------------------------------------------------------------------------------ topology

def _drop_degenerate(F):
    F = np.asarray(F)
    if not len(F):
        return F.reshape(0, 3)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    return F[ok]


def weld_f32(V, F):
    """Vertices that are one spot in float32 become one vertex (an STL keeps float32 positions only, so a reader
    joins exactly these). Returns (V float64 of the float32 positions, F re-indexed, degenerate faces dropped)."""
    V = np.asarray(V)
    V32 = np.ascontiguousarray(V if V.dtype == np.float32 else V.astype(np.float32))
    if not len(V32):
        return V32.astype(np.float64), np.zeros((0, 3), np.int64)
    # unique on the raw bytes of each row is far lighter than np.unique(axis=0) on floats
    key = V32.view(np.dtype((np.void, V32.dtype.itemsize * 3))).ravel()
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    F2 = _drop_degenerate(inv.ravel()[np.asarray(F, np.int64)])
    return V32[first].astype(np.float64), F2


def _drop_doubled(F):
    """Both copies of any face that appears more than once with the same three vertices (either winding):
    a collapsed sliver pyfqmr leaves behind. Removing one copy would leave a fin; removing both closes it."""
    if not len(F):
        return F
    key = np.sort(F, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    return F[cnt[inv.ravel()] == 1]


def _compact(V, F):
    used = np.zeros(len(V), bool)
    used[F.ravel()] = True
    if used.all():
        return V, F
    remap = np.cumsum(used) - 1
    return V[used], remap[F]


def clean_reduced(v, f):
    """What a pyfqmr reduction should be turned into instead of trimesh.Trimesh(v, f, process=True): positions as
    given (no tolerance merge), vertices joined only where float32 makes them one, degenerate faces and both
    copies of doubled faces dropped, unused vertices removed. Returns (V float64, F int64)."""
    V = np.asarray(v, np.float64)
    F = _drop_degenerate(np.asarray(f, np.int64))
    V, F = weld_f32(V, F)
    F = _drop_doubled(F)
    V, F = _compact(V, F)
    return V, F.astype(np.int64)


def closed(V, F, weld=True, wound=True):
    """True if every edge is used exactly twice, once in each direction (closed and consistently wound), judged on
    float32-joined positions (weld=True) as an STL reader will see them. wound=False only asks for every edge to be
    used exactly twice (trimesh's is_watertight). No trimesh object is built."""
    F = np.asarray(F, np.int64)
    if len(F) < 4:
        return False
    if weld:
        V, F = weld_f32(V, F)
        if len(F) < 4:
            return False
    n = int(F.max()) + 1
    a = F.ravel()
    b = np.roll(F, -1, axis=1).ravel()
    if not wound:
        k = np.minimum(a, b) * n + np.maximum(a, b)
        _, cnt = np.unique(k, return_counts=True)
        return bool((cnt == 2).all())
    fwd = a * n + b
    rev = b * n + a
    fwd.sort()
    if (np.diff(fwd) == 0).any():
        return False                      # the same directed edge twice: a fin, a flipped face or non-manifold
    rev.sort()
    return bool(np.array_equal(fwd, rev))


def open_edges(V, F, weld=True):
    """How many directed edges have no partner the other way (0 for a closed mesh)."""
    F = np.asarray(F, np.int64)
    if weld:
        V, F = weld_f32(V, F)
    if not len(F):
        return 0
    n = int(F.max()) + 1
    a = F.ravel()
    b = np.roll(F, -1, axis=1).ravel()
    return int((~np.isin(a * n + b, b * n + a)).sum())


def bodies(V, F, weld=True):
    """Number of edge-connected pieces (what a reader would report after loading the STL)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    F = np.asarray(F, np.int64)
    if weld:
        V, F = weld_f32(V, F)
    if not len(F):
        return 0
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    fid = np.tile(np.arange(len(F)), 3)
    o = np.lexsort((e[:, 1], e[:, 0]))
    e, fid = e[o], fid[o]
    same = (e[1:] == e[:-1]).all(axis=1)
    # only manifold edges join faces (an edge shared by 3+ faces pinches: a reader splits there)
    grp = np.r_[0, np.cumsum(~same)]
    cnt = np.bincount(grp)
    ok = same & (cnt[grp[1:]] == 2)
    i, j = fid[:-1][ok], fid[1:][ok]
    G = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(F), len(F)))
    return int(connected_components(G, directed=False)[0])


def volume(V, F):
    """Signed volume of a closed mesh (positive when it faces out)."""
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    if not len(F):
        return 0.0
    tot = 0.0
    for s in range(0, len(F), 1_000_000):                 # in blocks: three n x 3 temporaries, not 3 M x 3 at once
        t = F[s:s + 1_000_000]
        a, b, c = V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]
        tot += float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum())
    return tot / 6.0


# ------------------------------------------------------------------------------------------ STL

_REC = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])


def write_stl(path, V, F, header=b"Twoo STEP CAD Toolbox"):
    """Binary STL straight from arrays, in blocks (no Trimesh, no full copy of the triangles in float64)."""
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    with open(path, "wb") as fh:
        fh.write(header[:80].ljust(80, b" "))
        fh.write(np.uint32(len(F)).tobytes())
        for s in range(0, len(F), 500_000):
            t = F[s:s + 500_000]
            tri = V[t]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            ln = np.linalg.norm(n, axis=1)
            ln[ln == 0] = 1.0
            rec = np.zeros(len(t), _REC)
            rec["n"] = n / ln[:, None]
            rec["v"] = tri
            fh.write(rec.tobytes())
    return len(F)


def read_stl(path):
    """Binary STL -> (V float64, F) with vertices joined exactly as written (float32 equality), as slicers do."""
    with open(path, "rb") as fh:
        fh.seek(80)
        n = int(np.frombuffer(fh.read(4), "<u4")[0])
        rec = np.frombuffer(fh.read(50 * n), _REC, count=n)
    P = np.ascontiguousarray(rec["v"]).reshape(-1, 3)
    del rec
    ok = np.isfinite(P).all(axis=1).reshape(-1, 3).all(axis=1)          # (a NaN corner drops its triangle)
    F = np.arange(3 * n, dtype=np.int64).reshape(-1, 3)[ok]
    return weld_f32(P, F)


def is_binary_stl(path):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            fh.seek(80)
            n = int(np.frombuffer(fh.read(4), "<u4")[0])
        return str(path).lower().endswith(".stl") and size == 84 + 50 * n and n > 0
    except (OSError, IndexError, ValueError):
        return False


def stl_count(path):
    """Triangles in a binary STL, from its header."""
    with open(path, "rb") as fh:
        fh.seek(80)
        return int(np.frombuffer(fh.read(4), "<u4")[0])


LOAD_BYTES_PER_TRI = 540     # trimesh.load(process=True) of a binary STL peaked at 1,410 MB for 2.6 M triangles


def low_memory(n_tris):
    """True on the Potato profile, or when loading this mesh the usual way would take over a quarter of the memory
    free now. Then memory wins over speed: the NumPy loader below (about 400 MB less at the peak of a 2.6 M-triangle
    scan, but the later steps rebuild what trimesh's loader had cached: about 3 s more)."""
    if os.environ.get("TOSTEP_PROFILE", "") == "potato" or os.environ.get("TOSTEP_LOW_MEMORY") == "1":
        return True
    try:
        import psutil
        free = psutil.virtual_memory().available
    except Exception:  # noqa
        return False
    return n_tris * LOAD_BYTES_PER_TRI > 0.25 * free


def load_mesh(path):
    """A mesh file as a trimesh.Trimesh. When memory is short (low_memory) a binary STL is read straight into arrays
    (corners joined where float32 makes them one, as trimesh's process=True also does for an STL): 2.6 M triangles
    peaked at 938 MB against 1,410 MB through trimesh.load, and left 90 MB held against 435 MB (BATCH_A.md).
    Otherwise, and for anything but a binary STL: trimesh.load as before."""
    import trimesh
    if is_binary_stl(path) and low_memory(stl_count(path)):
        V, F = read_stl(path)
        return trimesh.Trimesh(V, F, process=False)
    return trimesh.load(path, force="mesh", process=True)


def stl_closed(V, F, wound=False):
    """(closed, pieces) as a reader of this mesh written as an STL will see it: positions rounded to float32 and
    joined where equal. A mesh that is closed in memory can fail this (two distinct vertices on one float32 spot
    pinch when the file is read back: Unslice's T-part read back as 3,720 pieces)."""
    V2, F2 = weld_f32(V, F)
    return closed(V2, F2, weld=False, wound=wound), bodies(V2, F2, weld=False)


# ------------------------------------------------------------------------------------------ silent steps
# Speeds measured on the 2-core cloud machine of 29 Nov 2026 (docs/research/BATCH_A.md, bench a1_calib.py); a
# 7th-gen i3 is up to about 2x slower per core, so the line gives that figure too.
#   pyfqmr: 1.3 M triangles 2.3-3.4 s, 3.9 M 6.6-10.5 s       -> about 400,000 triangles in per second
#   sewing triangle faces: 5,120 in 0.37 s, 20,480 in 6.7 s   -> grows with the square of the count past ~5,000
#   unify: 24,000-34,000 faces per second                      -> 25,000
#   Boolean union: not measured here; 2,000 faces per second is a guess on the slow side
def _model(kind, n):
    n = float(n)
    if kind == "reduce":
        return n / 400_000.0
    if kind == "sew":
        t = n / 14_000.0 * max(1.0, n / 5_120.0)
        if n > 20_000:      # (0.12.5) past 20,000 faces it grows faster than the square: 45,785 faces ran over 15 minutes on a slow laptop
            t = max(t, 6.7 * (n / 20_480.0) ** 3)
        return t
    if kind == "unify":
        return n / 25_000.0
    if kind == "fuse":
        return n / 2_000.0
    return n / 1_000.0


SILENT_MIN_S = 3.0           # below this a step is not worth a line


def estimate(kind, n):
    return _model(kind, n)


SLOW_FACTOR = 5      # the project's slowest target (a 7th-gen Core i3) may be up to 5 times slower than the
                     # 2-core machine the rates were measured on


def silent(log, what, n, kind="reduce", unit="triangles"):
    """One line before a native step that reports nothing until it ends (pyfqmr, sewing, unify, fuse), so the
    user knows the app is alive. Logged only when the step is likely to take SILENT_MIN_S or more, unless
    TOSTEP_SILENT_ALL=1. Returns the estimate in seconds."""
    s = estimate(kind, n)
    if log is not None and (s >= SILENT_MIN_S or os.environ.get("TOSTEP_SILENT_ALL") == "1"):
        lo = max(1, int(round(s)))
        if kind == "sew" and n > 20_000:
            log(f"{what} ({int(n):,} {unit}): silent until it ends, about {lo} s on a recent computer, up to "
                f"{SLOW_FACTOR * lo} s on an old laptop. Sewing grows faster than the number of faces, so on a slow or "
                "battery-limited computer it can take several times longer than that; if it does, it is still working "
                "(the app stops it by itself if it really stops answering)")
        else:
            log(f"{what} ({int(n):,} {unit}): silent until it ends, about {lo} s on a recent computer, up to "
                f"{SLOW_FACTOR * lo} s on an old laptop — it has not hung")
    return s


class Timer:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return time.time() - self.t
