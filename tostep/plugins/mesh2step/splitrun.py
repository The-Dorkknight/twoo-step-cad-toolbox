# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Slice a big mesh with flat cuts, convert the pieces (side by side, or one at a time), stitch them back (0.11.4).

The converter keeps one core busy (OpenCASCADE holds Python's interpreter lock), so a big scan leaves most of a laptop
idle for twenty minutes. A flat cut across the part gives pieces that are closed meshes of their own; each one is
converted in a process of its own with the settings that were decided once for the whole part, and the faces are sewn
together across the cuts.

    plan_cuts      where to cut: planes across the longest axis, near an equal share of the triangles each, at the
                   quietest spot nearby (few triangles crossing, no big flat face lying in the plane, the least
                   scanner roughness)
    slice_pieces   the pieces, each capped flat so it is a closed mesh (both sides of a cut share the same cut points)
    convert_split  the whole job: slice, run the pieces, stitch, check, report

Stitching: the flat caps are taken off each piece's STEP (a face lying in a cut plane, flat to the tolerance), what is
left is sewn together across the cuts with a tolerance a little over the fit tolerance, and the faces that continue
across a seam (a flat band, a cylinder) are merged again. If that does not give one closed solid the pieces are written
as separate solids and the log says so. A piece that fails to convert makes the whole job fall back to converting the
mesh whole (`SplitError`).

Slow computers: `pieces_at_a_time` is 1 on two cores, a low-memory machine or the Potato profile, so one piece is
converted after the other and nothing stalls.

docs/research/SLICE_STITCH.md has the numbers and the test bench (tools/slicebench.py).
"""
from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time

import numpy as np
import trimesh

MIN_TRIANGLES_AUTO = 400_000     # "auto" slices a mesh of at least this many triangles
TRIS_PER_PIECE = 250_000         # ... into about this many triangles each
MAX_PIECES = 8
FEATURE_WEIGHT = 0.0            # (off) a triangle on a crease would count this much more when the cuts are placed (plan_cuts; FACET_CLEANUP.md section 3)
PIECE_PLANE_RULE = "length"     # how a piece of a CAD mesh judges flat faces (see convert_split)
SEW_FACTOR = (2.5, 6.0)          # the sewing tolerance, in fit tolerances, tried in turn (then a Boolean fuse)
HEARTBEAT_S = 30.0

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class SplitError(Exception):
    """Slicing or one of the pieces did not work: the caller converts the mesh whole instead."""


# ------------------------------------------------------------------------------------------- how many
def pieces_for(n_tris, setting):
    """The number of pieces for a mesh of n_tris triangles. setting: off, auto, or a number."""
    s = str(setting if setting is not None else "off").strip().lower()
    if s in ("", "ask", "off", "no", "0", "1"):
        return 1
    if s == "auto":
        if n_tris < MIN_TRIANGLES_AUTO:
            return 1
        return int(min(MAX_PIECES, max(2, round(n_tris / TRIS_PER_PIECE))))
    try:
        return int(min(MAX_PIECES, max(1, int(float(s)))))
    except ValueError:
        return 1


def pieces_at_a_time(setting, n_pieces, physical=None, ram_gb=None, profile=None):
    """How many pieces run side by side. auto: one at a time on two cores or fewer, on under 6 GB of memory or on the
    Potato profile; otherwise one fewer than the physical cores (the laptop stays usable), at most one per 3 GB."""
    s = str(setting if setting is not None else "auto").strip().lower()
    if s not in ("", "auto"):
        try:
            return int(min(n_pieces, max(1, int(float(s)))))
        except ValueError:
            pass
    try:
        from tostep.core import perf
        physical = physical or perf._physical_cores()
        ram_gb = ram_gb if ram_gb is not None else perf._ram_gb()
    except Exception:  # noqa
        physical = physical or max(1, (os.cpu_count() or 2) // 2)
        ram_gb = ram_gb if ram_gb is not None else 0
    profile = (profile or os.environ.get("TOSTEP_PROFILE", "")).lower()
    if profile == "potato" or physical <= 2 or (ram_gb and ram_gb < 6):
        return 1
    n = max(1, physical - 1)
    if ram_gb:
        n = min(n, max(1, int(ram_gb // 3)))
    return int(min(n_pieces, n))


# ------------------------------------------------------------------------------------------- the cuts
def plan_cuts(mesh, n, axis=None):
    """(axis index, [cut positions]) for n pieces. Cuts across the longest axis, each near the place where an equal
    share of the triangles ends, moved (within a third of a piece) to the quietest spot: few triangles crossing the
    plane (a thin neck, a small cap), no big flat face facing along the axis lying in it (a cap would be mistaken
    for that face when the pieces are stitched) and the least scanner roughness (neighbouring triangles nearly parallel)."""
    ax = int(np.argmax(mesh.extents)) if axis is None else int(axis)
    lo, hi = float(mesh.bounds[0][ax]), float(mesh.bounds[1][ax])
    tri = np.asarray(mesh.triangles)[:, :, ax]
    tmin, tmax, cen = tri.min(1), tri.max(1), tri.mean(1)
    nb = 600
    edges = np.linspace(lo, hi, nb + 1)
    mid = 0.5 * (edges[:-1] + edges[1:])
    cross = np.searchsorted(np.sort(tmin), mid, side="right") - np.searchsorted(np.sort(tmax), mid, side="left")
    facing = np.abs(mesh.face_normals[:, ax]) > 0.98
    flat = np.histogram(cen[facing], bins=edges, weights=mesh.area_faces[facing])[0]
    # how rough the surface is at each place: the typical angle between neighbouring triangles, creases left out (a seam
    # through scanner noise is the hardest to sew; through a clean stretch it is the easiest)
    adj = np.asarray(mesh.face_adjacency)
    ang = np.asarray(mesh.face_adjacency_angles)
    keep = ang < np.radians(30.0)
    ex = cen[adj[keep]].mean(1)
    width = max(8.0 * float(np.median(mesh.edges_unique_length)), (hi - lo) / 80.0)    # coarse: triangles are sparse along x
    nr = max(8, int((hi - lo) / width))
    redges = np.linspace(lo, hi, nr + 1)
    ri = np.clip(np.searchsorted(redges, ex, side="right") - 1, 0, nr - 1)
    rc = np.bincount(ri, minlength=nr)
    rv = np.bincount(ri, weights=ang[keep], minlength=nr) / np.maximum(rc, 1)
    rough = np.interp(mid, 0.5 * (redges[:-1] + redges[1:]), rv)
    k = max(3, int(2 * width / ((hi - lo) / nb)) | 1)              # spread it by about a triangle-row width each side:
    pad = np.pad(rough, k // 2, mode="edge")                       # the middle of a clean stretch beats its edge
    rough = np.convolve(pad, np.ones(k) / k, mode="valid")
    score = (cross / max(float(cross.max()), 1.0) + 2.0 * flat / max(float(flat.max()), 1e-12)
             + 1.5 * rough / max(float(rough.max()), 1e-12))
    # (0.11.4) each piece should take about as long as the others, and the time goes where the detail is, not where
    # the triangles are: on the author's S99 two pieces of equal triangle count took 335 s and 108 s, and the slow
    # one had four times the creases (edges sharper than 20 degrees). So a triangle on a crease counts FEATURE_WEIGHT
    # times, and the cuts go where an equal share of that weighted count ends
    wt = np.ones(len(cen))
    sharp = adj[ang > np.radians(20.0)].ravel()
    if len(sharp):
        wt[np.unique(sharp)] += FEATURE_WEIGHT
    o = np.argsort(cen)
    srt, cw = cen[o], np.cumsum(wt[o])
    cuts = []
    for k in range(1, n):
        target = float(srt[min(len(srt) - 1, int(np.searchsorted(cw, cw[-1] * k / n)))])
        win = (hi - lo) * (1.0 / n) / 3.0
        sel = np.where(np.abs(mid - target) <= win)[0]
        if not len(sel):
            sel = np.array([int(np.argmin(np.abs(mid - target)))])
        cuts.append(float(mid[sel[int(np.argmin(score[sel]))]]) + 7.3e-4 * (hi - lo) / 100.0)
    cuts = sorted(set(cuts))
    return ax, cuts


def slice_pieces(mesh, ax, cuts):
    """The mesh cut at the planes `cuts` (positions along axis ax), each piece capped flat and closed."""
    nrm = np.zeros(3)
    nrm[ax] = 1.0
    if not mesh.is_watertight:
        raise SplitError("the mesh is not closed, so a flat cut cannot be capped")
    def one(body):
        rest, got = body, []
        for p in cuts:
            o = np.zeros(3)
            o[ax] = p
            try:
                lower = trimesh.intersections.slice_mesh_plane(rest, -nrm, o, cap=True)
                upper = trimesh.intersections.slice_mesh_plane(rest, nrm, o, cap=True)
            except Exception as e:  # noqa
                raise SplitError(f"the cut at {p:.3f} could not be capped ({e})")
            got.append(lower)
            rest = upper
        got.append(rest)
        return got

    # (0.11.4) each closed surface is cut and capped on its own: a sealed cavity cut through had its section capped
    # together with the outside's, the two caps overlapped and the piece was not closed. Cut separately, a piece
    # holds an outer half and a half-cavity, which the cavity rule (voids.py) turns into a cup when it is written,
    # and the stitch joins the two cups into one hollow solid
    bodies = mesh.split(only_watertight=False) if mesh.body_count > 1 else [mesh]
    per = [one(b) for b in bodies]
    out = []
    for k in range(len(cuts) + 1):
        parts = [pl[k] for pl in per if pl[k] is not None and len(pl[k].faces)]
        out.append(trimesh.util.concatenate(parts) if len(parts) > 1 else (parts[0] if parts else trimesh.Trimesh()))
    for i, m in enumerate(out):
        if len(m.faces) < 12:
            raise SplitError(f"piece {i + 1} is empty")
        m.merge_vertices()
        if not m.is_watertight:
            m.fill_holes()
        if not m.is_watertight or m.volume <= 0:
            raise SplitError(f"piece {i + 1} is not a closed mesh after the cut")
    return out


# ------------------------------------------------------------------------------------------- the pieces
# (0.11.4) A hard stop for a step that does not end: see tostep/core/hardstep.py
from tostep.core.hardstep import step_limit as _step_limit, stuck_step  # noqa: E402


class _Child:
    def __init__(self, k, n, spec, env, log):
        self.k, self.n, self.spec = k, n, spec
        self.frac, self.done, self.error, self.summary, self.started = 0.0, False, "", "", time.time()
        self.proc = subprocess.Popen([sys.executable, "-E", "-s", "-u", "-m", "tostep.core.worker", spec],
                                     cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding="utf-8", errors="replace", bufsize=1, env=env)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.q.put(line.rstrip("\n"))
        self.q.put(None)


def _run_pieces(files, params, scale, parallel, log, progress, base_env, p0, p1):
    """Run the pieces (files: [(stl, step)]), `parallel` at a time. Returns each piece's summary text."""
    n = len(files)
    pending = list(range(n))
    running = {}
    summaries = [""] * n
    fracs = [0.0] * n
    stuck, retried = [], set()
    last = time.time()
    t0 = time.time()
    threads = max(1, int(float(base_env.get("TOSTEP_THREADS", "0") or 0)
                         or max(1, (os.cpu_count() or 2) // 2)) // max(1, parallel))
    env = dict(base_env)
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[k] = str(threads)
    env["TOSTEP_PARENT_PID"] = str(os.getpid())
    try:
        while pending or running:
            while pending and len(running) < parallel:
                k = pending.pop(0)
                stl, step = files[k]
                spec = os.path.splitext(stl)[0] + ".job.json"
                with open(spec, "w", encoding="utf-8") as fh:
                    json.dump({"plugin": "mesh2step", "src": stl, "out": step, "params": params}, fh)
                running[k] = _Child(k, n, spec, env, log)
                log(f"Piece {k + 1} of {n}: started ({len(running)} running"
                    + (", one at a time" if parallel == 1 else f", {parallel} at a time") + ")")
            got = False
            for k, ch in list(running.items()):
                while True:
                    try:
                        line = ch.q.get_nowait()
                    except queue.Empty:
                        break
                    got = True
                    last = time.time()
                    if line is None:
                        ch.proc.wait()
                        if ch.error or ch.proc.returncode != 0 or not os.path.exists(files[k][1]):
                            raise SplitError(f"piece {k + 1} failed: " + (ch.error or f"the worker stopped (exit code {ch.proc.returncode})"))
                        summaries[k] = ch.summary
                        fracs[k] = 1.0
                        log(f"Piece {k + 1} of {n}: done in {time.time() - ch.started:.0f} s")
                        del running[k]
                        break
                    if line.startswith("@@"):
                        try:
                            m = json.loads(line[2:])
                        except ValueError:
                            continue
                        if "p" in m:
                            fracs[k] = float(m["p"])
                        elif "l" in m:
                            log(f"[piece {k + 1}/{n}] {m['l']}")
                            hb = stuck_step(m["l"])
                            if hb and hb[1] > _step_limit(hb[0]):
                                stuck.append((k, hb))
                        elif "s" in m:
                            ch.summary = m["s"]
                        elif "e" in m:
                            ch.error = m["e"]
                    elif line.strip():
                        log(f"[piece {k + 1}/{n}] {line}")

            while stuck:
                k, (step, secs) = stuck.pop(0)
                ch = running.get(k)
                if ch is None:
                    continue
                try:
                    ch.proc.kill()
                    ch.proc.wait(timeout=20)
                except Exception:  # noqa
                    pass
                del running[k]
                if k in retried:
                    raise SplitError(f"piece {k + 1} stopped again in its step '{step}' ({int(secs // 60)} min)")
                retried.add(k)
                log(f"Piece {k + 1} of {n}: stopped, its step '{step}' had run {int(secs // 60)} min without ending "
                    "(OpenCASCADE cannot be interrupted, so it is stopped from outside). Converting the piece again as an "
                    "exact faceted solid, which needs none of the steps that can stick.")
                stl, step_file = files[k]
                spec = os.path.splitext(stl)[0] + ".job.json"
                with open(spec, "w", encoding="utf-8") as fh:
                    json.dump({"plugin": "mesh2step", "src": stl, "out": step_file,
                               "params": {**params, "mode": "faceted"}}, fh)
                try:
                    os.remove(step_file)
                except OSError:
                    pass
                running[k] = _Child(k, n, spec, env, log)
                fracs[k] = 0.0
            progress(p0 + (p1 - p0) * sum(fracs) / n)
            if not got:
                time.sleep(0.25)
                if time.time() - last > HEARTBEAT_S:
                    last = time.time()
                    el = time.time() - t0
                    log(f"  … still converting the pieces: {n - len(pending) - len(running)} done, {len(running)} running, "
                        f"{len(pending)} waiting ({int(el // 60)}:{int(el % 60):02d})")
    except BaseException:
        for ch in running.values():
            try:
                ch.proc.kill()
            except Exception:  # noqa
                pass
        raise
    return summaries


# ------------------------------------------------------------------------------------------- the stitch
def _is_cap(face, ax, planes, tol, c):
    """The cut plane the face lies in (to the tolerance), or None. (0.11.4) Any face whose corners and surface all
    lie within the tolerance of a cut plane counts, whatever way its own plane faces: the first rule (a flat face
    facing along the axis to 0.999) left the tiny tilted facets that sit right on the cut (their corners shifted a
    few thousandths of a millimetre by the piece's own reduction) in place, and they blocked the join on the bench
    in scan mode and on the author's S99."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopAbs import TopAbs_VERTEX
    coords = []
    for v in c._explore(face, TopAbs_VERTEX):
        p = c._S(c.BRep_Tool, "Pnt")(c._cast("Vertex", v))
        coords.append([p.X(), p.Y(), p.Z()][ax])
    if not coords:
        return None
    for q in planes:
        if max(abs(x - q) for x in coords) > tol:
            continue
        sf = BRepAdaptor_Surface(face)
        if not sf.GetType().name.endswith("Plane"):
            # a curved face with its corners on the cut may still bulge away from it: look inside it as well
            u0, u1, v0, v1 = sf.FirstUParameter(), sf.LastUParameter(), sf.FirstVParameter(), sf.LastVParameter()
            if not all(map(np.isfinite, (u0, u1, v0, v1))):
                continue
            pts = [sf.Value(u0 + (u1 - u0) * a, v0 + (v1 - v0) * b) for a in (0.1, 0.5, 0.9) for b in (0.1, 0.5, 0.9)]
            if max(abs([p.X(), p.Y(), p.Z()][ax] - q) for p in pts) > tol:
                continue
        return q
    return None


def _open_piece(shape, ax, planes, tol, c):
    """The shape with the faces lying in `planes` removed; also how many were removed."""
    from OCP.BRepTools import BRepTools_ReShape
    from OCP.TopAbs import TopAbs_FACE
    rs = BRepTools_ReShape()
    n = 0
    for f in c._explore(shape, TopAbs_FACE):
        face = c._cast("Face", f)
        if _is_cap(face, ax, planes, tol, c) is not None:
            rs.Remove(face)
            n += 1
    return rs.Apply(shape), n


def _merge_seams(solid, tol, c):
    """The faces a cut split in two merged back (same plane, same cylinder...), if the result is still a sealed solid.
    (0.11.4) A dense CAD cylinder cut across came back as 4 faces against 3 whole: the merge joined the two halves of
    the round face, but the merged face failed the geometry check, so the unmerged one was kept. A shape fix after
    the merge makes it valid (3 faces, the same volume)."""
    merged = c._unify(solid, tol)
    if c._sealed(merged):
        return merged
    try:
        from OCP.ShapeFix import ShapeFix_Shape
        fx = ShapeFix_Shape(merged)
        fx.Perform()
        fixed = fx.Shape()
        if c._sealed(fixed) and c._count_faces(fixed) <= c._count_faces(solid):
            return fixed
    except Exception:  # noqa
        pass
    return solid


def _fuse(shapes, tol, c, log):
    """(0.11.4) The second way to join: a Boolean union of the closed pieces (each piece is a valid closed solid on
    its own), with a fuzzy tolerance so faces that meet within it count as touching. Slower than sewing, but it
    does not need the two sides of a cut to have the same edges. None if it does not give one closed solid."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    try:
        from OCP.collections import List_TopoDS_Shape as TopTools_ListOfShape
    except ImportError:
        from OCP.TopTools import TopTools_ListOfShape
    t = time.time()
    from tostep.core import meshnp
    meshnp.silent(log, "Stitching: Boolean union of the pieces (OpenCASCADE)", sum(c._count_faces(x) for x in shapes),
                  "fuse", "faces")
    try:
        args, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
        args.Append(shapes[0])
        for sh in shapes[1:]:
            tools.Append(sh)
        op = BRepAlgoAPI_Fuse()
        op.SetArguments(args)
        op.SetTools(tools)
        op.SetFuzzyValue(2.0 * tol)
        op.SetRunParallel(False)
        op.Build()
        if not op.IsDone():
            log("Stitching: the Boolean union did not finish")
            return None
        res = op.Shape()
        n_solids = sum(1 for _ in c._explore(res, c.TopAbs_SOLID))
        if n_solids != 1 or not c._sealed(res):
            log(f"Stitching: the Boolean union gave {n_solids} solid(s), not one closed one")
            return None
        res = _merge_seams(res, tol, c)
        log(f"Stitching: joined by a Boolean union instead (fuzzy tolerance {2.0 * tol:.3f} mm, {time.time() - t:.0f} s)")
        return res
    except Exception as e:  # noqa
        log(f"Stitching: the Boolean union failed ({e})")
        return None


def _fill_cut_gaps(sewn, ax, cuts_mm, sew_tol, c, log):
    """(0.11.4) What sewing leaves open on a cut, closed with a flat face. On the real S99 the pieces fitted one
    stretch of the cut outline differently (a 13.5 mm straight edge on one side, the curve on the other, 0.26 mm
    apart), so after sewing three free edges remained, all exactly in the cut plane. Such a gap is flat, so a plane
    face bounded by it closes it. Only gaps whose every point lies in a cut plane are filled, so nothing else can be
    papered over. Returns the shape sewn again with the fillers, or None (nothing to fill / not on a cut)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
    fb = ShapeAnalysis_FreeBounds(sewn, sew_tol, False, False)
    if any(True for _ in c._explore(fb.GetOpenWires(), TopAbs_EDGE)):
        return None
    fills = []
    for w in c._explore(fb.GetClosedWires(), TopAbs_WIRE):
        wire = c._cast("Wire", w)
        xs = []
        for e in c._explore(wire, TopAbs_EDGE):
            cv = BRepAdaptor_Curve(c._cast("Edge", e))
            for t in np.linspace(cv.FirstParameter(), cv.LastParameter(), 7):
                p = cv.Value(t)
                xs.append([p.X(), p.Y(), p.Z()][ax])
        if not xs or not any(max(abs(x - q) for x in xs) <= sew_tol for q in cuts_mm):
            return None
        mk = BRepBuilderAPI_MakeFace(wire, True)
        if not mk.IsDone():
            return None
        fills.append(mk.Face())
    if not fills:
        return None
    s2 = BRepBuilderAPI_Sewing(sew_tol, True, True, True, False)
    s2.Add(sewn)
    for f in fills:
        s2.Add(f)
    s2.Perform()
    log(f"Stitching: {len(fills)} gap(s) left on the cut after sewing, closed with flat faces")
    return s2.SewedShape()


def stitch(step_files, ax, cuts_mm, tol, log):
    """One solid from the pieces' STEP files. Returns (shape, n_caps_removed, stitched: bool)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.BRep import BRep_Builder
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopoDS import TopoDS_Compound
    from . import classic as c
    shapes = [c.read_step(f) for f in step_files]
    opened, removed = [], 0
    for k, sh in enumerate(shapes):
        planes = [q for q in ((cuts_mm[k - 1] if k > 0 else None), (cuts_mm[k] if k < len(cuts_mm) else None)) if q is not None]
        o, n = _open_piece(sh, ax, planes, tol, c)
        if n == 0:
            log(f"Stitching: piece {k + 1} has no flat face in its cut plane(s): it cannot be told where to join")
        removed += n
        opened.append(o)
    log(f"Stitching: {removed} flat cap face(s) taken off the {len(shapes)} pieces")
    from tostep.core import meshnp
    n_f = sum(c._count_faces(o) for o in opened)
    for fac in SEW_FACTOR:
        meshnp.silent(log, f"Stitching: sewing the pieces at {fac:g} x the tolerance (OpenCASCADE)", n_f, "sew", "faces")
        sew = BRepBuilderAPI_Sewing(tol * fac, True, True, True, False)
        for o in opened:
            for shell in c._explore(o, TopAbs_SHELL):
                sew.Add(shell)
        sew.Perform()
        sewn = sew.SewedShape()
        for attempt in ("sewn", "filled"):
            if attempt == "filled":
                sewn = _fill_cut_gaps(sewn, ax, cuts_mm, tol * fac, c, log)
                if sewn is None:
                    break
            solid, n_solid, n_open = c._shells_to_solid(sewn, lambda *a: None)
            if n_solid == 1 and not n_open:
                solid = _merge_seams(solid, tol, c)
                if c._sealed(solid):
                    how = "" if attempt == "sewn" else ", a gap on the cut closed with a flat face"
                    log(f"Stitching: sewn into one closed solid (sewing tolerance {tol * fac:.3f} mm{how})")
                    return solid, removed, True
        log(f"Stitching: sewing at {tol * fac:.3f} mm left {n_open} open shell(s) and {n_solid} solid(s); trying more")
    fused = _fuse(shapes, tol, c, log)
    if fused is not None:
        return fused, removed, True
    b = BRep_Builder()
    comp = TopoDS_Compound()
    b.MakeCompound(comp)
    for sh in shapes:
        b.Add(comp, sh)
    log("Stitching: the pieces would not sew into one solid; they are written as separate solids")
    return comp, removed, False


_SUM = re.compile(r"planes (\d+), cyl/sphere (\d+), NURBS (\d+), faceted regions (\d+)")


# ------------------------------------------------------------------------------------------- the job
def prep_whole(mesh, tol_units, log):
    """(0.11.4) A scan is denoised and reduced ONCE, as a whole, before it is cut (classic.scan_prep does the same
    steps on a whole mesh). Done per piece, the light Taubin denoise rounded each piece's fresh cut edge its own way
    and the two sides no longer met (the author's S99: "the pieces would not sew into one solid"); and each piece
    was reduced to the full 150,000-triangle budget, so two pieces did twice the fitting work of the whole part
    (669 s against 428 s on his laptop). Returns the prepared mesh."""
    from . import classic as c
    v0 = np.array(mesh.vertices)
    trimesh.smoothing.filter_taubin(mesh, iterations=3)
    move = np.linalg.norm(np.asarray(mesh.vertices) - v0, axis=1)
    log(f"Denoised lightly, the whole part at once (3 Taubin passes; points moved {float(np.median(move)):.3f} "
        f"typically, {float(np.percentile(move, 99)):.3f} for 99 % of them, in the file's units)")
    for target in (c.SCAN_PREREDUCE, 2 * c.SCAN_PREREDUCE):
        if len(mesh.faces) <= target:
            break
        r = c.plain_reduce(mesh, target, log, max_move=tol_units / 2.0)
        if r is not None:
            r.merge_vertices()
            if r.is_watertight:
                mesh = r
                break
    return mesh


def _whole_route(mesh, scale, pp, params, log):
    """(0.11.4) The engine and the Ladder route are read off the WHOLE part, once, and every piece follows them.
    Read per piece, the author's S99 (whole: route mixed, lathe 55 %, lathe shapes fitted first) became two
    "organic" pieces (lathe 40 % and 32 %), and the organic route fits no lathe or round shapes at all: the turned
    tip came out as a patchwork of freeform patches ("porridge-y even where I would expect lathe to make clean
    rounds"). Returns the whole part's routing numbers for the pieces (TOSTEP_WHOLE_SIGNALS), or None."""
    try:
        from . import classic as cc, ladder
        mm = mesh.copy()
        if scale != 1.0:
            mm.apply_scale(scale)
        ctx = cc.MeshCtx(mm)
        sig = ladder.signals(ctx)
        r, why = ladder.route(sig)
        if str(params.get("engine") or "") == "auto":
            from . import quadfit
            ok, why_not = quadfit.suitable(ctx)
            if not ok:
                pp["engine"] = "ladder"
                log(f"Engine for the whole part: Ladder (not for Quad patches: {why_not})")
        if str(params.get("route") or "auto") in ("", "auto"):
            log(f"Route for the whole part: {r} ({why}); every piece follows it")
        return {k: float(sig[k]) for k in ("flat_sharp", "perp", "lathe_curved", "sharp30_len")}
    except Exception as e:  # noqa  (the pieces then decide for themselves, as before)
        log(f"(The route could not be read off the whole part: {e}; each piece decides its own)")
        return None


def convert_split(in_path, out_path, params, scale, n_pieces, parallel_setting="auto", log=None, progress=None,
                  cuts=None, axis=None, workdir=None, keep=False):
    """Slice, convert the pieces, stitch, check. `params` is the coerced job dictionary of the mesh2step plugin."""
    import shutil
    import tempfile
    from . import classic as c
    log = log or (lambda s: None)
    progress = progress or (lambda f: None)
    t0 = time.time()
    from tostep.core import meshnp
    mesh = meshnp.load_mesh(in_path)    # (0.11.5, TODO A4) a binary STL straight into arrays
    mesh.merge_vertices()
    if not mesh.is_watertight:
        # a scan is rarely closed as it comes: the scan clean-up (loose pieces out, holes filled) first, so the cuts can be capped
        from . import scanclean
        mesh = scanclean.clean(mesh, str(params.get("scan_cleanup") or "auto"), log)
        mesh.merge_vertices()
    n_tris = len(mesh.faces)
    diag = float(np.linalg.norm(mesh.extents)) * scale
    tol = float(params.get("tol") or 0) or max(0.01, 5e-4 * diag)
    if cuts is None:
        ax, cuts = plan_cuts(mesh, n_pieces, axis)
    else:
        ax = int(np.argmax(mesh.extents)) if axis is None else int(axis)
        cuts = sorted(float(x) for x in cuts)
    n = len(cuts) + 1
    log(f"Slicing the {n_tris:,}-triangle mesh into {n} pieces across {'xyz'[ax]} at "
        + ", ".join(f"{x:.2f}" for x in cuts) + " (the settings are decided once, for the whole part)")
    scan_mode = str(params.get("scan_mode") or "auto")
    if scan_mode == "auto":
        try:
            from . import scandetect
            scan_mode = "scan" if scandetect.assess(mesh)["likely"] else "cad"
        except Exception:  # noqa
            scan_mode = "cad"
    # (the same rule as a whole mesh: a scan of 20,000 triangles or fewer is left as it is, classic.scan_prep)
    prepped = (scan_mode == "scan" and n_tris > 20000 and str(params.get("scan_cleanup") or "auto") != "off"
               and not params.get("smooth"))
    tex = str(params.get("texture") or "off")
    if tex != "off":
        # (0.11.4) once, on the whole part, before the cut: done per piece, the skin near a cut would be worked out
        # from different neighbourhoods on the two sides and the cut edges would no longer meet
        from . import texture
        mesh = texture.apply(mesh, tol / scale, tex, log, unit=scale)
    if prepped:
        mesh = prep_whole(mesh, tol / scale, log)
    pieces = slice_pieces(mesh, ax, cuts)
    log("Pieces: " + ", ".join(f"{len(m.faces):,} triangles" for m in pieces))
    progress(0.04)
    pp = dict(params, split="off", tol=tol, scan_mode=scan_mode, texture="off")   # (texture: done above)
    whole_sig = _whole_route(mesh, scale, pp, params, log)
    if scan_mode != "scan":
        # (0.11.4) the cut adds many short edges along each piece's rim (a coarse CAD cylinder: 1,152 points on the cut
        # against 385 on its own end), and Classic's flat-face test counts border edges, so every facet row of the
        # cylinder looked half sharp and was kept as a flat face: 75 faces sliced against 3 whole. Measured by border
        # length instead (the option Classic already has) the piece gives 3 faces again
        pp["plane_rule"] = PIECE_PLANE_RULE
        # and the sharp-edge angle Classic would pick for the whole part, not one per piece (10 to 12 degrees on the
        # bench bar's pieces against 11 whole); Ladder picks its own by route, so it is left to it
        if str(params.get("engine") or "classic") == "classic" and float(params.get("crease_angle") or 30) == 30.0:
            a = np.degrees(mesh.face_adjacency_angles)
            a = a[a < 30]
            if len(a) > 50:
                pp["crease_angle"] = float(min(30.0, max(10.0, 3 * np.percentile(a, 90))))
    own = workdir is None
    work = workdir or tempfile.mkdtemp(prefix="tostep_split_", dir=os.environ.get("TOSTEP_SPLIT_TMP") or None)
    os.makedirs(work, exist_ok=True)
    try:
        files = []
        from tostep.core import meshnp
        for k, m in enumerate(pieces):
            stl = os.path.join(work, f"piece{k + 1}.stl")
            # (0.11.5, TODO A3) "closed" as the piece's own process will read it back: an STL keeps float32 positions
            # only, so two distinct vertices on one spot pinch on reading. Checked before the piece is handed out
            ok, nb = meshnp.stl_closed(m.vertices, m.faces)
            if not ok:
                raise SplitError(f"piece {k + 1} is closed in memory but would not be closed when written as an STL "
                                 f"and read back ({nb} piece(s))")
            meshnp.write_stl(stl, m.vertices, m.faces)       # (0.11.5, TODO A4) straight from the arrays
            files.append((stl, os.path.join(work, f"piece{k + 1}.step")))
        par = pieces_at_a_time(parallel_setting if parallel_setting not in (None, "") else params.get("split_parallel"), n)
        log(f"Converting {n} pieces, " + ("one at a time" if par == 1 else f"{par} at a time"))
        env = dict(os.environ)
        env["TOSTEP_PIN_PLANES"] = f"{ax}:" + ",".join(repr(x * scale) for x in cuts)
        if whole_sig:
            env["TOSTEP_WHOLE_SIGNALS"] = json.dumps(whole_sig)
        if not prepped:
            env["TOSTEP_REF_DIAG"] = repr(diag)
            env["TOSTEP_REF_AREA"] = repr(float(mesh.area) * scale * scale)
        if prepped:
            env["TOSTEP_PREPPED"] = "1"
        sums = _run_pieces(files, pp, scale, par, log, progress, env, 0.05, 0.85)
        progress(0.86)
        cuts_mm = [x * scale for x in cuts]
        shape, caps, ok = stitch([f[1] for f in files], ax, cuts_mm, tol, log)
        progress(0.92)
        rep = c.Report(out_path=str(out_path))
        rep.n_input_tris = n_tris
        rep.route = f"sliced into {n} pieces" + ("" if ok else ", NOT stitched")
        rep.tol = tol
        c._VOID_LOG[0] = log
        c.write_step(shape, out_path)
        back = c.read_step(out_path)
        rep.is_solid = any(True for _ in c._explore(back, c.TopAbs_SOLID)) and c._sealed(back) if ok else False
        rep.is_valid = True if rep.is_solid else c.BRepCheck_Analyzer(back).IsValid()
        rep.n_faces = c._count_faces(back)
        tot = [0, 0, 0, 0]
        for s in sums:
            mm = _SUM.search(s or "")
            if mm:
                tot = [a + int(b) for a, b in zip(tot, mm.groups())]
        rep.n_planes, rep.n_primitives, rep.n_nurbs, rep.n_faceted_regions = max(0, tot[0] - caps), tot[1], tot[2], tot[3]
        if ok and tot[3] == 0:
            # (no facet regions: every face of the stitched solid is a real surface, so count them there, after the
            # seams were merged; the pieces' sums counted a cylinder cut in two as two)
            from OCP.BRepAdaptor import BRepAdaptor_Surface
            kinds = [BRepAdaptor_Surface(c._cast("Face", f)).GetType().name for f in c._explore(back, c.TopAbs_FACE)]
            rep.n_planes = sum(k.endswith("Plane") for k in kinds)
            rep.n_primitives = sum(k.endswith(("Cylinder", "Sphere", "Cone", "Torus")) for k in kinds)
            rep.n_nurbs = len(kinds) - rep.n_planes - rep.n_primitives
        if ok:
            rep.step_volume = c._volume(back)
        rep.mesh_volume = float(abs(meshnp.volume(mesh.vertices, mesh.faces))) * scale ** 3   # (0.11.5, A4: no copy)
        m_mm = mesh if scale == 1.0 else trimesh.Trimesh(np.asarray(mesh.vertices) * scale, mesh.faces, process=False)
        rep.mean_dev, rep.max_dev = c.measure_deviation(m_mm, back, tol)
        rep.worst_at = c._DEBUG.pop("worst_at", ())
        rep.seconds = time.time() - t0
        rep.ok = True
        progress(1.0)
        log(rep.summary())
        return rep
    finally:
        if own and not keep:
            shutil.rmtree(work, ignore_errors=True)


def maybe_run(job, p):
    """The plugin's hook: the job's report when the mesh was sliced and stitched, or None to convert it whole (the
    setting is off, the mesh is too small for auto, or slicing / a piece did not work; the log says which)."""
    setting = str(p.get("split") or "off")
    if setting in ("off", "ask"):
        return None
    try:
        from tostep.core import meshnp
        if meshnp.is_binary_stl(job.src):
            # (0.11.5, TODO A4) the triangle count is in the file's header: the whole mesh was loaded only to count it
            n = pieces_for(meshnp.stl_count(job.src), setting)
        else:
            mesh = trimesh.load(job.src, force="mesh", process=True)
            n = pieces_for(len(mesh.faces), setting)
            del mesh
        if n < 2:
            return None
        return convert_split(job.src, job.out, p, job.scale, n, p.get("split_parallel"), log=job.log, progress=job.progress)
    except SplitError as e:
        job.log(f"Slicing did not work ({e}): converting the mesh whole instead")
        return None
