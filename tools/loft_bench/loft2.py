# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(research bench, not part of the app; run: LOFT_DIR=<folder with piece2.stl> python3 loft2.py piece2.stl) Loft bench v2: find stretches of a scan where one smooth closed outline fits every slice, loft each, measure."""
import sys, time, numpy as np, trimesh
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter, gaussian_filter1d
import loft_proto as L
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopoDS import TopoDS
N = L.N
DEV_OK = 0.16        # an outline must be within this of the scan's own slice to take part (mm)
MIN_RUN = 8.0        # shortest stretch worth lofting (mm)

def poly_dist(a, b):
    """largest distance from points of a to polyline b (closed)"""
    t = cKDTree(b)
    d, i = t.query(a)
    # also distance to segments: refine with nearest-vertex neighbours
    best = d.copy()
    for off in (-1, 1):
        j = (i + off) % len(b); p, q = b[i], b[j]
        e = q - p; w = np.clip(np.einsum("ij,ij->i", a - p, e) / np.maximum(np.einsum("ij,ij->i", e, e), 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(a - (p + w[:, None] * e), axis=1))
    return best

def densify(xy, step=0.05):
    cl = np.vstack([xy, xy[:1]]); out = []
    for p, q in zip(cl[:-1], cl[1:]):
        n = max(1, int(np.linalg.norm(q - p) / step)); out.append(p + (q - p) * (np.arange(n) / n)[:, None])
    return np.vstack(out)

def run(piece="piece2.stl", step=0.25, sig_t=0.75, name="loft_runs.step"):
    T = time.time()
    m = trimesh.load(L.P + piece); ax = int(np.argmax(m.extents)); lo = m.bounds[0][ax]; hi = m.bounds[1][ax]
    u = np.zeros(3); v = np.zeros(3); u[(ax + 1) % 3] = 1; v[(ax + 2) % 3] = 1
    ts = np.arange(lo + 1.0, hi - 1.0, step)
    raw = [L.loop_at(m, ax, t, u, v) for t in ts]
    good = np.array([x is not None for x in raw])
    cen = np.array([x.mean(0) if x is not None else (np.nan, np.nan) for x in raw])
    # centres drift slowly: fill gaps, smooth
    for k in (0, 1): cen[:, k] = np.interp(ts, ts[good], cen[good, k])
    C = gaussian_filter1d(cen, 8.0 / step, axis=0, mode="nearest")
    R = np.zeros((len(ts), N)); star = np.zeros(len(ts), bool)
    for i, x in enumerate(raw):
        if x is None: continue
        r = L.radial(x, C[i])
        if r is not None: R[i] = r; star[i] = True
    Rs = gaussian_filter(R, sigma=(sig_t / step, 0.6), mode=("nearest", "wrap"))
    th = np.linspace(0, 2 * np.pi, N, endpoint=False) - np.pi
    loops = np.stack([C[:, :1] + Rs * np.cos(th), C[:, 1:] + Rs * np.sin(th)], axis=-1)
    dev = np.full(len(ts), 9.9)
    for i, x in enumerate(raw):
        if x is None or not star[i]: continue
        dd = np.r_[poly_dist(densify(x, 0.1), loops[i]), poly_dist(densify(loops[i], 0.1), x)]
        dev[i] = np.percentile(dd, 98)               # a few noisy points do not count; a missed notch does
    print("98th-percentile outline gap by position:", [(round(ts[i]-lo,0), round(dev[i],2)) for i in range(0, len(ts), 12)])
    ok = dev < DEV_OK
    print("sections %d, fit within %.2f mm: %d (%.0f %%)" % (len(ts), DEV_OK, ok.sum(), 100 * ok.mean()))
    # runs of ok sections
    runs, i = [], 0
    while i < len(ts):
        if ok[i]:
            j = i
            while j + 1 < len(ts) and ok[j + 1]: j += 1
            if ts[j] - ts[i] >= MIN_RUN: runs.append((i, j))
            i = j + 1
        else: i += 1
    print("stretches:", [(round(ts[a] - lo, 1), round(ts[b] - lo, 1)) for a, b in runs])
    shapes, nfaces, pts_all, covered = [], 0, [], np.zeros(0)
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    bld = BRep_Builder(); comp = TopoDS_Compound(); bld.MakeCompound(comp)
    for a, b in runs:
        sub = list(range(a, b + 1))
        keep = [sub[0], sub[-1]]
        while True:                                   # adaptive: worst-predicted section, spaced >= 1.5 mm
            ks = sorted(keep); worst, wi = 0, None
            for p, q in zip(ks[:-1], ks[1:]):
                for k in range(p + 1, q):
                    if min(ts[k] - ts[p], ts[q] - ts[k]) < 1.5: continue
                    w = (ts[k] - ts[p]) / (ts[q] - ts[p]); e = np.linalg.norm((1 - w) * loops[p] + w * loops[q] - loops[k], axis=1).max()
                    if e > worst: worst, wi = e, k
            if wi is None or worst < 0.03 or len(keep) > 60: break
            keep.append(wi)
        ks = sorted(keep)
        fill = True
        while fill:                                   # no gap wider than 4 mm
            fill = False
            for p, q in zip(ks[:-1], ks[1:]):
                if ts[q] - ts[p] > 4.0: ks = sorted(ks + [(p + q) // 2]); fill = True; break
        thr = BRepOffsetAPI_ThruSections(True, False, 1e-6); thr.CheckCompatibility(False)
        for k in ks:
            p3 = np.zeros((N, 3)); p3[:, ax] = ts[k]; p3[:, (ax + 1) % 3] = loops[k][:, 0]; p3[:, (ax + 2) % 3] = loops[k][:, 1]
            thr.AddWire(L.wire_of(p3))
        thr.Build(); s = thr.Shape(); valid = BRepCheck_Analyzer(s).IsValid()
        g = GProp_GProps(); BRepGProp.VolumeProperties_s(s, g)
        # mesh volume of the same stretch for comparison
        sl = m.slice_plane([ts[a] - lo + lo if False else 0, 0, 0], [1, 0, 0]) if False else None
        nf = sum(1 for _ in L.iter_faces(s)); nfaces += nf
        print("  loft %.1f-%.1f mm: %d of %d sections kept, %d faces, valid %s, volume %.0f" % (ts[a] - lo, ts[b] - lo, len(ks), len(sub), nf, valid, abs(g.Mass())))
        bld.Add(comp, s)
        sel = []
        for fc in L.iter_faces(s):
            f = TopoDS.Face(fc); sf = BRepAdaptor_Surface(f)
            for uu in np.linspace(sf.FirstUParameter(), sf.LastUParameter(), 900):
                for vv in np.linspace(sf.FirstVParameter(), sf.LastVParameter(), 400):
                    q = sf.Value(uu, vv); sel.append((q.X(), q.Y(), q.Z()))
        pts_all.append(np.array(sel))
        covered = np.append(covered, [ts[a] + 0.3, ts[b] - 0.3])
    sm, _ = trimesh.sample.sample_surface(m, 120000, seed=1)
    inside = np.zeros(len(sm), bool)
    for k in range(0, len(covered), 2): inside |= (sm[:, ax] > covered[k]) & (sm[:, ax] < covered[k + 1])
    d = cKDTree(np.vstack(pts_all)).query(sm[inside])[0]
    print("mesh->loft over lofted stretches (%d points): mean %.4f  p99 %.4f  max %.4f mm" % (inside.sum(), d.mean(), np.percentile(d, 99), d.max()))
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    w = STEPControl_Writer(); w.Transfer(comp, STEPControl_AsIs); w.Write(name)
    print("faces from loft: %d   total %.1f s" % (nfaces, time.time() - T))
    return ts - lo, dev, [(ts[a] - lo, ts[b] - lo) for a, b in runs]

if __name__ == "__main__":
    run(*sys.argv[1:2])
