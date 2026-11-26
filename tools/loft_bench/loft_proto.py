# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(research bench, not part of the app) Loft prototype: slice a stretch of a scan finely, keep a few sections, fit each as a closed spline, loft, measure."""
import sys, time, numpy as np, trimesh
from scipy.spatial import cKDTree
from OCP.gp import gp_Pnt
from OCP.collections import HArray1_gp_Pnt as TColgp_HArray1OfPnt
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE

import os
P = os.path.join(os.environ.get("LOFT_DIR", "."), "")      # folder holding the piece STL files
N = 192
SIG_T = 0.75
MINGAP = 1.5
MAXGAP = 4.0

def loop_at(m, ax, t, u, v):
    o = np.zeros(3); o[ax] = t
    n = np.zeros(3); n[ax] = 1
    s = m.section(plane_origin=o, plane_normal=n)
    if s is None: return None
    polys = []
    for d in s.discrete:
        if len(d) > 3 and np.allclose(d[0], d[-1], atol=1e-6): polys.append(d[:-1])
    if len(polys) != 1: return None
    d = polys[0]
    xy = np.c_[d @ u, d @ v]
    # counter-clockwise
    a = 0.5 * np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1])
    if a < 0: xy = xy[::-1]
    return xy

def radial(xy, c):
    """r(theta) at N equal angles about c (outline must wind once round c and be nearly star-shaped)"""
    d = xy - c
    ang = np.arctan2(d[:, 1], d[:, 0]); r = np.hypot(d[:, 0], d[:, 1])
    wind = np.unwrap(ang); 
    if abs(abs(wind[-1] - wind[0]) - 2 * np.pi) > 0.8: return None
    o = np.argsort(ang)
    th = np.linspace(0, 2 * np.pi, N, endpoint=False) - np.pi
    # median of the vertices in each angular bin keeps a noisy back-step from folding the outline
    return np.interp(th, ang[o], r[o], period=2 * np.pi)

def resample(xy, ref):
    """N points by arc length, start where the loop crosses the ray from `ref` along +u"""
    c = xy.mean(0) if ref is None else ref
    ang = np.arctan2(xy[:, 1] - c[1], xy[:, 0] - c[0])
    k = int(np.argmin(np.abs(ang)))                     # nearest vertex to +u direction
    xy = np.roll(xy, -k, axis=0)
    cl = np.vstack([xy, xy[:1]])
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cl, axis=0), axis=1))]
    s = np.linspace(0, seg[-1], N, endpoint=False)
    return np.c_[np.interp(s, seg, cl[:, 0]), np.interp(s, seg, cl[:, 1])]

def wire_of(pts3):
    arr = TColgp_HArray1OfPnt(1, len(pts3))
    for i, p in enumerate(pts3): arr.SetValue(i + 1, gp_Pnt(*map(float, p)))
    it = GeomAPI_Interpolate(arr, True, 1e-6)
    it.Perform()
    e = BRepBuilderAPI_MakeEdge(it.Curve()).Edge()
    return BRepBuilderAPI_MakeWire(e).Wire()

def main(piece="piece2.stl", t0=2.0, t1=56.0, step=0.25, keep=2.0):
    m = trimesh.load(P + piece)
    ax = int(np.argmax(m.extents)); lo = m.bounds[0][ax]
    u = np.zeros(3); v = np.zeros(3); u[(ax + 1) % 3] = 1; v[(ax + 2) % 3] = 1
    T = time.time()
    ts = np.arange(lo + t0, lo + t1 + 1e-9, step)
    raw = []
    for t in ts:
        xy = loop_at(m, ax, t, u, v)
        if xy is None: print("section at", round(t - lo, 2), "is not one closed loop"); return
        raw.append(xy)
    from scipy.ndimage import gaussian_filter1d
    C = gaussian_filter1d(np.array([x.mean(0) for x in raw]), 8.0 / step, axis=0, mode="nearest")   # centre drifts slowly
    R = []
    for x, c0 in zip(raw, C):
        r = radial(x, c0)
        if r is None: print("outline is not star-shaped about the axis"); return
        R.append(r)
    R = np.array(R)
    print("sliced %d sections in %.1f s" % (len(ts), time.time() - T))
    from scipy.ndimage import gaussian_filter
    R = gaussian_filter(R, sigma=(SIG_T / step, 0.6), mode=("nearest", "wrap"))
    th = np.linspace(0, 2 * np.pi, N, endpoint=False) - np.pi
    loops = np.stack([C[:, :1] + R * np.cos(th), C[:, 1:] + R * np.sin(th)], axis=-1)
    # adaptive choice of sections: keep first/last, add the section worst predicted by linear interpolation
    keepi = [0, len(ts) - 1]
    tol = 0.03
    while True:
        worst, wi = 0, None
        ks = sorted(keepi)
        for a, b in zip(ks[:-1], ks[1:]):
            for i in range(a + 1, b):
                if min(ts[i] - ts[a], ts[b] - ts[i]) < MINGAP: continue
                w = (ts[i] - ts[a]) / (ts[b] - ts[a])
                pred = (1 - w) * loops[a] + w * loops[b]
                e = np.linalg.norm(pred - loops[i], axis=1).max()
                if e > worst: worst, wi = e, i
        if wi is None or worst < tol or len(keepi) > 60: break
        keepi.append(wi)
    ks = sorted(keepi)
    print("kept %d of %d sections (linear-interp error %.3f mm)" % (len(ks), len(ts), worst))
    done = False
    while not done:                                   # no gap wider than MAXGAP (a spline overshoots in a long gap)
        done = True
        for a, b in zip(ks[:-1], ks[1:]):
            if ts[b] - ts[a] > MAXGAP:
                ks = sorted(ks + [(a + b) // 2]); done = False; break
    ar = lambda p: 0.5*abs(np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]))
    print("kept at", np.round(ts[ks]-lo,1).tolist()); print("areas", [round(ar(loops[i])) for i in ks])
    th = BRepOffsetAPI_ThruSections(True, False, 1e-6)
    for i in ks:
        pts3 = np.zeros((N, 3)); pts3[:, ax] = ts[i]; pts3[:, (ax + 1) % 3] = loops[i][:, 0]; pts3[:, (ax + 2) % 3] = loops[i][:, 1]
        th.AddWire(wire_of(pts3))
    th.CheckCompatibility(False)
    th.Build()
    shp = th.Shape()
    nf = sum(1 for _ in iter_faces(shp))
    ok = BRepCheck_Analyzer(shp).IsValid()
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(shp, g)
    print("loft: faces %d, valid %s, volume %.2f, build %.1f s" % (nf, ok, abs(g.Mass()), time.time() - T))
    # deviation: mesh surface points in the stretch vs loft surface samples
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopoDS import TopoDS
    pts = []
    for fc in iter_faces(shp):
        f = TopoDS.Face(fc); sf = BRepAdaptor_Surface(f)
        u0, u1, v0, v1 = sf.FirstUParameter(), sf.LastUParameter(), sf.FirstVParameter(), sf.LastVParameter()
        for uu in np.linspace(u0, u1, 1200):
            for vv in np.linspace(v0, v1, 500):
                q = sf.Value(uu, vv); pts.append((q.X(), q.Y(), q.Z()))
    pts = np.array(pts)
    sm, _ = trimesh.sample.sample_surface(m, 60000, seed=1)
    sel = (sm[:, ax] > lo + t0 + 0.3) & (sm[:, ax] < lo + t1 - 0.3)
    sm = sm[sel]
    d1 = cKDTree(pts).query(sm)[0]                    # mesh -> loft
    for a in range(0, 56, 4):
        q = (sm[:, ax] - lo - t0 >= a) & (sm[:, ax] - lo - t0 < a + 4)
        if q.sum(): print("  t %2d-%2d: n %5d mean %.3f p99 %.3f max %.3f" % (a + t0, a + t0 + 4, q.sum(), d1[q].mean(), np.percentile(d1[q], 99), d1[q].max()))
    print("mesh->loft deviation: mean %.4f  p99 %.4f  max %.4f mm" % (d1.mean(), np.percentile(d1, 99), d1.max()))
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    w = STEPControl_Writer(); w.Transfer(shp, STEPControl_AsIs); w.Write("loft_grip.step")
    print("total %.1f s" % (time.time() - T))

def iter_faces(s):
    ex = TopExp_Explorer(s, TopAbs_FACE)
    while ex.More():
        yield ex.Current(); ex.Next()

if __name__ == "__main__":
    main()
