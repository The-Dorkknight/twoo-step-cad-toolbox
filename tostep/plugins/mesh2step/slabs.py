# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
slabs — the slab route (0.11.5, TODO B1; docs/research/SLAB_ROUTE.md, from LESSONS_FROM_UNSLICE.md §2).

A prismatic part (a plate, a bracket, a block with holes: every face exactly flat or exactly square to one axis) is
a stack of slabs. Between two consecutive vertex heights along that axis the cross-section cannot change, so:

  1. pick the axis: x, y or z where every facet is flat to it or square to it (most flat area first);
  2. take one exact section half-way between each pair of consecutive distinct vertex heights;
  3. join neighbouring sections that are the same shape into one slab;
  4. draw each slab's section as a sketch (straight runs as lines, round runs as true arcs and circles: holes come
     out as cylinders) and extrude it over the slab's height (holes are inner loops of the one face);
  5. fuse the slabs, merge faces that share one surface;
  6. keep the result only if it is one closed valid solid that passes the deviation check both ways (every mesh
     point within the tolerance of the STEP, every STEP point within the tolerance plus the mesh's own chord sag
     of the mesh) and the volume agrees to 1 %; otherwise nothing is written and the usual engines run.

It costs milliseconds to decide "not a slab part" (any curved, tilted or noisy facet ends it), so it is tried
first in the Ladder engine (the Quick and Draft presets, and Standard for any part Quad patches does not take).
Never fires on scans (no exactly flat levels). Not tried: tilted axes, several axes at once, nearly-flat levels.
Switch: `slabs` (on by default in the Ladder engine), `--no-slabs`, TOSTEP_SLABS=0.
"""
from __future__ import annotations

import os
import time

import numpy as np
import trimesh

FLAT_COS = 1.0 - 1e-6       # a facet is flat to the axis when |n . a| >= this (0.08 degrees)
WALL_SIN = 1e-3             # ... and a wall square to it when |n . a| <= this (0.06 degrees)
SHARE_MIN = 0.9995          # that much of the area must be one or the other
MAX_LEVELS = 400            # more distinct heights than this: not a slab part (and too many sections to be cheap)
MAX_SLABS = 60              # more slabs than this after grouping: fall through (fusing them gets slow)
VOLUME_MAX = 0.01           # STEP volume within 1 % of the mesh's


class NotSlabs(Exception):
    """This part is not for the slab route (the message says why)."""


def axis_shares(m):
    """For x, y, z: (flat area share, wall area share). Flat = facet normal along the axis, wall = square to it."""
    N = np.asarray(m.face_normals)
    A = np.asarray(m.area_faces)
    tot = float(A.sum()) or 1.0
    out = []
    for k in range(3):
        c = np.abs(N[:, k])
        out.append((float(A[c >= FLAT_COS].sum()) / tot, float(A[c <= WALL_SIN].sum()) / tot))
    return out


def pick_axis(m):
    """The axis to stack along (0, 1, 2), or raise NotSlabs. Several can qualify (a box): most flat area first."""
    sh = axis_shares(m)
    ok = [k for k in range(3) if sh[k][0] > 0 and sh[k][0] + sh[k][1] >= SHARE_MIN]
    if not ok:
        best = max(range(3), key=lambda k: sh[k][0] + sh[k][1])
        raise NotSlabs(f"{100 * (1 - sh[best][0] - sh[best][1]):.2f} % of the surface is neither flat to nor square "
                       f"to any of x, y, z")
    return sorted(ok, key=lambda k: -sh[k][0])


def levels(m, k, eps):
    h = np.sort(np.asarray(m.vertices)[:, k])
    keep = np.r_[True, np.diff(h) > eps]
    return h[keep]


def _same(g1, g2, tol):
    if g1 is None or g2 is None:
        return False
    d = g1.symmetric_difference(g2).area
    return d <= 1e-3 * tol * max(g1.length, g2.length) + 1e-9 * max(g1.area, 1e-12)


def _face_kinds(shape):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from tostep.plugins.mesh2step import classic as c
    kinds = [BRepAdaptor_Surface(c._cast("Face", f)).GetType().name for f in c._explore(shape, c.TopAbs_FACE)]
    pl = sum(k.endswith("Plane") for k in kinds)
    pr = sum(k.endswith(("Cylinder", "Sphere", "Cone", "Torus")) for k in kinds)
    return pl, pr, len(kinds) - pl - pr


def _fuse_all(solids, tol):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    try:
        from OCP.collections import List_TopoDS_Shape as ListOfShape
    except ImportError:
        from OCP.TopTools import TopTools_ListOfShape as ListOfShape
    if len(solids) == 1:
        return solids[0]
    args, tools = ListOfShape(), ListOfShape()
    args.Append(solids[0])
    for s in solids[1:]:
        tools.Append(s)
    op = BRepAlgoAPI_Fuse()
    op.SetArguments(args)
    op.SetTools(tools)
    op.SetFuzzyValue(max(1e-6, 0.01 * tol))
    op.SetRunParallel(False)
    op.Build()
    if not op.IsDone():
        raise NotSlabs("the slabs would not fuse")
    return op.Shape()


def build(m, k, tol, log, strict=False):
    """The solid for mesh m stacked along axis k (0, 1, 2): (shape, slabs [(h0, h1)], notes). Raises NotSlabs."""
    from tostep.plugins.mesh2step import profile2d as p2
    from tostep.plugins.mesh2step import classic as c
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from tostep.core import meshnp
    axis = "xyz"[k]
    diag = float(np.linalg.norm(m.extents))
    H = levels(m, k, max(1e-6 * diag, 1e-7))
    if len(H) < 2:
        raise NotSlabs("the part has no extent along that axis")
    if len(H) - 1 > MAX_LEVELS:
        raise NotSlabs(f"{len(H)} distinct heights along {axis}")
    secs = []
    for a, b in zip(H[:-1], H[1:]):
        g = p2.section(m, axis, 0.5 * (a + b))
        secs.append(g)
    # neighbours with the same section are one slab
    slabs = []                   # [h0, h1, geometry]
    for (a, b), g in zip(zip(H[:-1], H[1:]), secs):
        if g is None or g.is_empty:
            slabs.append([a, b, None])
            continue
        if slabs and slabs[-1][2] is not None and _same(slabs[-1][2], g, tol):
            slabs[-1][1] = b
        else:
            slabs.append([a, b, g])
    slabs = [s for s in slabs if s[2] is not None]
    if not slabs:
        raise NotSlabs("no cross-section found")
    if len(slabs) > MAX_SLABS:
        raise NotSlabs(f"{len(slabs)} different slabs (more than {MAX_SLABS})")
    notes, solids = [], []
    for h0, h1, g in slabs:
        simple = p2.outlines_from(g, 0.25 * tol, min_area=tol * tol)
        dense = p2.outlines_from(g, 0.0, min_area=tol * tol)
        if len(simple) != len(dense):
            raise NotSlabs("a section's islands could not be matched")
        d = [0.0, 0.0, 0.0]
        d[k] = float(h1 - h0)
        want = float(g.area) * float(h1 - h0)

        def make(smooth):
            got = []
            for ol, dn in zip(simple, dense):
                f = p2._face(axis, ol, float(h0), tol, dn, smooth=smooth, notes=notes if smooth else None,
                             strict=strict)
                pr = BRepPrimAPI_MakePrism(f, gp_Vec(*d))
                pr.Build()
                if not pr.IsDone():
                    raise NotSlabs("a slab could not be extruded")
                got.append(pr.Shape())
            return got, sum(c._volume(x) for x in got)

        # each slab must hold its section's area times its height (a wrongly wound hole adds instead of cuts)
        lim = 0.005 * want + tol * float(g.length) * float(h1 - h0)
        got, have = make(True)
        if want > 0 and abs(have - want) > lim and strict:
            # (0.11.7, strict outlines) this slab alone again with straight segments, not the whole route given up
            got2, have2 = make(False)
            if abs(have2 - want) <= lim:
                notes.append(f"slab at {h0:.3f}: smooth outline held {have:.2f} of {want:.2f} mm³ → straight segments")
                got, have = got2, have2
        if want > 0 and abs(have - want) > lim:
            raise NotSlabs(f"a slab's volume ({have:.2f}) does not match its section ({want:.2f} mm³)")
        solids.extend(got)
    n_f = sum(c._count_faces(s) for s in solids)
    meshnp.silent(log, "Slab route: fusing the slabs (OpenCASCADE)", n_f, "fuse", "faces")
    shape = _fuse_all(solids, tol)
    shape = c._unify(shape, max(1e-6, tol * 0.05))
    from OCP.ShapeFix import ShapeFix_Shape
    fx = ShapeFix_Shape(shape)
    fx.Perform()
    return fx.Shape(), [(float(a), float(b)) for a, b, _ in slabs], notes


def _check(m, shape, tol, ctx_sag):
    """(ok, why, mesh->STEP max, STEP->mesh max). Mesh points (vertices and samples) must be within tol of the STEP;
    STEP points within tol plus the mesh's own chord sag of the mesh (a true circle lies outside its facets)."""
    from tostep.plugins.mesh2step import classic as c
    tm = c.shape_to_mesh(shape, max(tol * 0.1, 1e-4))
    if tm is None:
        return False, "the STEP could not be drawn for the check", float("nan"), float("nan")
    V = np.asarray(m.vertices)
    S, _ = trimesh.sample.sample_surface(m, 4000, seed=1)
    P = np.vstack([V[:: max(1, len(V) // 20000)], S])
    d1 = np.concatenate([trimesh.proximity.closest_point(tm, P[i:i + 500])[1] for i in range(0, len(P), 500)])
    Q = np.asarray(tm.vertices)
    Q = Q[:: max(1, len(Q) // 20000)]
    d2 = np.concatenate([trimesh.proximity.closest_point(m, Q[i:i + 500])[1] for i in range(0, len(Q), 500)])
    a, b = float(d1.max()), float(d2.max())
    if a > tol:
        return False, f"the mesh is {a:.4f} mm from the slab solid (tolerance {tol:.4g})", a, b
    if b > tol + ctx_sag:
        return False, f"the slab solid is {b:.4f} mm from the mesh (tolerance {tol:.4g} + chord sag {ctx_sag:.4f})", a, b
    return True, "", a, b


def _chord_sag(m):
    """How far a true round surface may sit outside this mesh's facets: for each pair of neighbouring wall facets
    meeting at a shallow angle, the sag of a circle through them (edge length L, bend theta: L * theta / 8)."""
    ang = np.asarray(m.face_adjacency_angles)
    if not len(ang):
        return 0.0
    e = np.asarray(m.face_adjacency_edges)
    V = np.asarray(m.vertices)
    tri_w = np.asarray(m.faces)[np.asarray(m.face_adjacency)]
    # the chord across the bend is the facet width, not the shared edge: use the third points' distance
    o = np.asarray(m.face_adjacency_unshared)
    L = np.linalg.norm(V[o[:, 0]] - V[o[:, 1]], axis=1)
    shallow = (ang > 1e-6) & (ang < np.radians(30))
    if not shallow.any():
        return 0.0
    del e, tri_w
    return float((L[shallow] * ang[shallow] / 8.0).max())


def try_convert(src, dst, kw, log=None, progress=None):
    """The slab route for this file: its Report if it was accepted (the STEP is written to dst), else None (the log
    says why, in one line). Never raises for a part that is simply not for it."""
    from tostep.plugins.mesh2step import classic as c
    from tostep.core import meshnp
    log = log or (lambda s: None)
    if str(kw.get("mode") or "surface") == "faceted" or not kw.get("slabs", True) \
            or os.environ.get("TOSTEP_SLABS", "1") == "0":
        return None
    t0 = time.time()
    try:
        m = meshnp.load_mesh(src)
        m.merge_vertices()
        try:                                     # (the same clean-up a mesh gets in classic._load_mesh)
            m.update_faces(m.nondegenerate_faces())
            m.update_faces(m.unique_faces())
        except AttributeError:
            m.remove_degenerate_faces()
            m.remove_duplicate_faces()
        m.remove_unreferenced_vertices()
        scale = float(kw.get("scale") or 1.0)
        if scale != 1.0:
            m.apply_scale(scale)
        if not m.is_watertight:
            raise NotSlabs("the mesh is not closed")
        from tostep.plugins.mesh2step import meshfix
        meshfix.fix_normals(m)                   # (an exporter's facets can be wound either way: the volume needs one)
        if m.volume < 0:
            m.invert()
        axes = pick_axis(m)
        diag = float(np.linalg.norm(m.extents))
        tol = float(kw.get("tol") or 0.0) or max(0.01, 5e-4 * diag)
        log(f"Slab route: every facet is flat to or square to {', '.join('xyz'[k] for k in axes)}: trying slabs first")
        sag = _chord_sag(m)
        why = ""
        for k in axes:
            try:
                shape, slabs, notes = build(m, k, tol, log, strict=bool(kw.get("strict_outlines", False)))
            except NotSlabs as e:
                why = f"along {'xyz'[k]}: {e}"
                continue
            except Exception as e:  # noqa  (an OpenCASCADE failure: fall through)
                why = f"along {'xyz'[k]}: {e.__class__.__name__}"
                continue
            if not c._sealed(shape):
                why = f"along {'xyz'[k]}: the fused slabs are not one closed valid solid"
                continue
            ok, why2, a, b = _check(m, shape, tol, sag)
            if not ok:
                why = f"along {'xyz'[k]}: {why2}"
                continue
            vm, vs = abs(float(m.volume)), c._volume(shape)
            if vm > 0 and abs(vs - vm) > VOLUME_MAX * vm:
                why = f"along {'xyz'[k]}: volume {vs:.2f} against the mesh's {vm:.2f} mm³"
                continue
            c._VOID_LOG[0] = log
            c.write_step(shape, dst)
            back = c.read_step(dst)
            rep = c.Report(out_path=str(dst))
            rep.n_input_tris = len(m.faces)
            rep.is_solid = c._sealed(back)
            rep.is_valid = c.BRepCheck_Analyzer(back).IsValid()
            if not (rep.is_solid and rep.is_valid):
                why = f"along {'xyz'[k]}: the STEP did not read back as one closed valid solid"
                continue
            rep.n_faces = c._count_faces(back)
            rep.n_planes, rep.n_primitives, rep.n_nurbs = _face_kinds(back)
            rep.mesh_volume, rep.step_volume = vm, c._volume(back)
            rep.tol = tol
            rep.mean_dev, rep.max_dev = c.measure_deviation(m, back, tol)
            rep.worst_at = c._DEBUG.pop("worst_at", ())
            rep.route = f"slabs along {'xyz'[k]}"
            rep.seconds = time.time() - t0
            rep.ok = True
            log(f"Slab route: {len(slabs)} slab(s) along {'xyz'[k]} → {rep.n_faces} faces ({rep.n_planes} planes, "
                f"{rep.n_primitives} cylinders/round, {rep.n_nurbs} other); mesh within {a:.4f} mm, STEP within "
                f"{b:.4f} mm of the mesh; {rep.seconds:.1f} s")
            if notes:
                log("  sketch: " + "; ".join(notes[:6]) + (" …" if len(notes) > 6 else ""))
            if kw.get("save_labelled"):
                log("Labelled STL not saved: the slab route builds the solid from sections, not from the mesh's faces.")
            if progress:
                progress(1.0)
            log(rep.summary())
            return rep
        log(f"Slab route: not used ({why}); converting as usual")
        return None
    except NotSlabs as e:
        if os.environ.get("TOSTEP_SLABS_VERBOSE") == "1":
            log(f"Slab route: not for this part ({e})")
        return None
    except Exception as e:  # noqa  (never lose the job over the first try)
        log(f"Slab route: stopped ({e.__class__.__name__}: {e}); converting as usual")
        return None
