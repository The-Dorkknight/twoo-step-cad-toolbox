# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Choose bodies before converting, for every tool (0.12.4).

The cheap way: look at the INPUT FILE, before any conversion, and leave the unwanted bodies out of it.

  list_bodies(path)                      one row per separate body, numbered the same way every time
  filter_file(path, exclude, out_dir)    a copy of the file with those bodies left out (same kind of file)

A mesh (STL, OBJ, PLY, 3MF, OFF): a body is a connected piece of surface. Listing is one pass over the
triangles (no repair, no fitting). A CAD file (STEP, IGES, BREP): a body is a solid (a surface model with no
solids lists its shells). Listing is one read of the file (no sewing, no repair, no meshing except a coarse
picture).

Because the unwanted bodies are removed from the input, every tool (mesh to STEP, Jetwash, CAD to STEP, a
plug-in someone adds later) works on a smaller job and needs no code of its own. The numbering is the same
as the OpenSCAD tab's: left to right, then front to back, then bottom to top.
"""
from __future__ import annotations

import base64
import os

import numpy as np

MESH_EXT = (".stl", ".obj", ".ply", ".3mf", ".off")
CAD_EXT = (".stp", ".step", ".igs", ".iges", ".brep", ".brp", ".p21", ".stpz", ".gz")
MAX_PREVIEW = 2500          # triangles kept per body for the little picture
MAX_BODIES = 400            # beyond this a list is no use to a person: the page is told to convert everything


class BodiesError(Exception):
    """A sentence for the person."""


def kind_of(path):
    ext = os.path.splitext(str(path))[1].lower()
    return "mesh" if ext in MESH_EXT else "cad" if ext in CAD_EXT else ""


def _order_key(lo, hi):
    return (tuple(round(float(x), 3) for x in lo), tuple(round(float(x), 3) for x in hi))


def _preview(T):
    if len(T) > MAX_PREVIEW:
        T = T[np.random.default_rng(0).choice(len(T), MAX_PREVIEW, replace=False)]
    return base64.b64encode(np.ascontiguousarray(T, dtype=np.float32).tobytes()).decode("ascii")


# ====================================================================== meshes
def _load_mesh(path):
    try:
        import trimesh
        m = trimesh.load(str(path), force="mesh", process=False)
    except Exception as e:      # noqa: the sentence is for the user
        raise BodiesError(f"Could not read that mesh: {e}")
    if m is None or not len(getattr(m, "faces", [])):
        raise BodiesError("That file holds no triangles")
    return m


def _components(m):
    """Face-index arrays, one per connected piece, ordered (left to right, front to back, bottom to top)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    F = np.asarray(m.faces)
    V = np.asarray(m.vertices, dtype=np.float64)
    # corners that sit at the same place are one vertex (STL stores every triangle on its own)
    key = np.round(V / max(float(np.ptp(V, axis=0).max()) * 1e-7, 1e-9)).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    G = inv[F]                                           # (nf, 3) merged vertex ids
    n = int(inv.max()) + 1
    a = np.concatenate([G[:, 0], G[:, 1]])
    b = np.concatenate([G[:, 1], G[:, 2]])
    g = coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(n, n))
    _, lab_v = connected_components(g, directed=False)
    lab_f = lab_v[G[:, 0]]
    order = np.argsort(lab_f, kind="stable")
    cuts = np.flatnonzero(np.diff(lab_f[order])) + 1
    groups = np.split(order, cuts)
    P = V[F]                                              # (nf, 3, 3)
    keyed = []
    for idx in groups:
        pts = P[idx].reshape(-1, 3)
        keyed.append((_order_key(pts.min(axis=0), pts.max(axis=0)), idx))
    keyed.sort(key=lambda k: k[0])
    return [k[1] for k in keyed], P


def _mesh_volume(T):
    v = np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum() / 6.0
    return abs(float(v))


def _list_mesh(path, preview):
    m = _load_mesh(path)
    groups, P = _components(m)
    rows = []
    for i, idx in enumerate(groups[:MAX_BODIES + 1], 1):
        T = P[idx]
        lo, hi = T.reshape(-1, 3).min(axis=0), T.reshape(-1, 3).max(axis=0)
        r = {"n": i, "size": [round(float(x), 3) for x in (hi - lo)], "origin": [round(float(x), 3) for x in lo],
             "volume": round(_mesh_volume(T), 3), "faces": int(len(idx))}
        if preview and len(groups) <= MAX_BODIES:
            r["tris"] = _preview(T)
        rows.append(r)
    return rows, len(groups)


def _filter_mesh(path, exclude, out_path):
    import trimesh
    m = _load_mesh(path)
    groups, P = _components(m)
    keep = [g for i, g in enumerate(groups, 1) if i not in set(exclude)]
    if not keep:
        raise BodiesError("Every body is deselected, so there is nothing to convert.")
    T = np.concatenate([P[g] for g in keep])
    V = T.reshape(-1, 3)
    out = trimesh.Trimesh(vertices=V, faces=np.arange(len(V)).reshape(-1, 3), process=False)
    out.export(out_path, file_type="stl")
    return len(groups), len(keep)


# ====================================================================== CAD
def _sniff(path):
    """'iges' | 'brep' | 'step' by content, falling back to the name."""
    with open(path, "rb") as f:
        text = f.read(4096).decode("latin-1", "ignore")
    if "ISO-10303-21" in text.upper():
        return "step"
    if text.startswith("DBRep_DrawableShape") or text.startswith("CASCADE Topology"):
        return "brep"
    lines = text.splitlines()
    if lines and len(lines[0]) >= 80 and lines[0][72:73] in ("S", "s") and any(l[72:73] == "G" for l in lines[:6] if len(l) > 72):
        return "iges"
    ext = os.path.splitext(path)[1].lower()
    return {".igs": "iges", ".iges": "iges", ".brep": "brep", ".brp": "brep"}.get(ext, "step")


def _unwrap(src, tmpdir):
    """The real file inside a .stpz or .gz, else the file itself."""
    import gzip
    import shutil
    import zipfile
    low = src.lower()
    if low.endswith(".gz"):
        out = os.path.join(tmpdir, os.path.basename(src)[:-3] or "inner")
        with gzip.open(src, "rb") as a, open(out, "wb") as b:
            shutil.copyfileobj(a, b)
        return out
    if low.endswith(".stpz") or zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if n.lower().endswith((".stp", ".step", ".p21", ".igs", ".iges", ".brep"))]
            if not names:
                raise BodiesError("That zip file holds no STEP, IGES or BREP file")
            return z.extract(names[0], tmpdir)
    return src


def _read_shape(path, kind):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.Interface import Interface_Static
    if kind == "brep":
        from OCP.BRep import BRep_Builder
        from OCP.BRepTools import BRepTools
        from OCP.TopoDS import TopoDS_Shape
        shape = TopoDS_Shape()
        if not BRepTools.Read_s(shape, path, BRep_Builder()):
            raise BodiesError("Could not read that BREP file")
        return shape
    if kind == "iges":
        from OCP.IGESControl import IGESControl_Reader
        Interface_Static.SetCVal_s("read.iges.unit", "MM")
        r = IGESControl_Reader()
        if r.ReadFile(path) != IFSelect_RetDone:
            raise BodiesError("Could not read that IGES file (is it really IGES?)")
    else:
        from OCP.STEPControl import STEPControl_Reader
        Interface_Static.SetCVal_s("xstep.cascade.unit", "MM")
        r = STEPControl_Reader()
        if r.ReadFile(path) != IFSelect_RetDone:
            raise BodiesError("Could not read that STEP file")
    r.TransferRoots()
    shape = r.OneShape()
    if shape.IsNull():
        raise BodiesError("The file holds no geometry")
    return shape


def _read_cad(path):
    """The shape in a STEP / IGES / BREP file, read as it is (no repair), plus the temp folder to tidy up."""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="tostep_bodies_")
    try:
        real = _unwrap(str(path), tmp)
        return _read_shape(real, _sniff(real)), tmp
    except BodiesError:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    except Exception as e:      # noqa: the sentence is for the user
        shutil.rmtree(tmp, ignore_errors=True)
        raise BodiesError(str(e) or e.__class__.__name__)


def _explore(shape, kind):
    from OCP.TopExp import TopExp_Explorer
    e = TopExp_Explorer(shape, kind)
    while e.More():
        yield e.Current()
        e.Next()


def _static(cls, name):
    return getattr(cls, name + "_s", None) or getattr(cls, name)


def _bbox(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    try:
        _static(BRepBndLib, "AddOptimal")(shape, b, False, False)
    except Exception:           # noqa
        _static(BRepBndLib, "Add")(shape, b)
    p0, p1 = b.CornerMin(), b.CornerMax()
    return np.array([p0.X(), p0.Y(), p0.Z()]), np.array([p1.X(), p1.Y(), p1.Z()])


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    p = GProp_GProps()
    _static(BRepGProp, "VolumeProperties")(shape, p)
    return p.Mass()


def _triangles(shape, lin):
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.IMeshTools import IMeshTools_Parameters
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    q = IMeshTools_Parameters()
    q.Deflection, q.Angle, q.Relative, q.InParallel, q.MinSize = lin, 0.5, False, True, 2.0 * lin
    BRepMesh_IncrementalMesh(shape, q)
    out = []
    for f in _explore(shape, TopAbs_FACE):
        f = _static(TopoDS, "Face")(f)
        loc = TopLoc_Location()
        tri = _static(BRep_Tool, "Triangulation")(f, loc)
        if tri is None or tri.NbTriangles() == 0:
            continue
        tr = loc.Transformation()
        V = np.array([[p.X(), p.Y(), p.Z()] for p in (tri.Node(i).Transformed(tr) for i in range(1, tri.NbNodes() + 1))])
        T = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
        if f.Orientation().name.endswith("REVERSED"):
            T = T[:, ::-1]
        out.append(V[T])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def _bodies_of(shape):
    """(label, shapes): the solids, else the free shells, else nothing to choose between. Ordered."""
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    sols = list(_explore(shape, TopAbs_SOLID))
    what = "solid"
    if not sols:
        sols, what = list(_explore(shape, TopAbs_SHELL)), "shell"
    keyed = []
    for s in sols:
        lo, hi = _bbox(s)
        keyed.append((_order_key(lo, hi), s))
    keyed.sort(key=lambda k: k[0])
    return what, [k[1] for k in keyed]


def _list_cad(path, preview):
    import shutil
    from OCP.TopAbs import TopAbs_FACE
    shape, tmp = _read_cad(path)
    try:
        what, parts = _bodies_of(shape)
        rows = []
        for i, s in enumerate(parts[:MAX_BODIES + 1], 1):
            lo, hi = _bbox(s)
            try:
                vol = abs(_volume(s)) if what == "solid" else 0.0
            except Exception:       # noqa
                vol = 0.0
            r = {"n": i, "size": [round(float(x), 3) for x in (hi - lo)], "origin": [round(float(x), 3) for x in lo],
                 "volume": round(vol, 3), "faces": sum(1 for _ in _explore(s, TopAbs_FACE))}
            if preview and len(parts) <= MAX_BODIES:
                try:
                    T = _triangles(s, max(float(np.linalg.norm(hi - lo)) * 0.01, 1e-4))
                    r["tris"] = _preview(T)
                except Exception:   # noqa: a picture is an extra
                    pass
            rows.append(r)
        return rows, len(parts)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _filter_cad(path, exclude, out_path):
    import shutil
    from OCP.BRep import BRep_Builder
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_StepModelType, STEPControl_Writer
    from OCP.TopoDS import TopoDS_Compound
    shape, tmp = _read_cad(path)
    try:
        what, parts = _bodies_of(shape)
        keep = [s for i, s in enumerate(parts, 1) if i not in set(exclude)]
        if not keep:
            raise BodiesError("Every body is deselected, so there is nothing to convert.")
        comp, b = TopoDS_Compound(), BRep_Builder()
        b.MakeCompound(comp)
        for s in keep:
            b.Add(comp, s)
        w = STEPControl_Writer()
        w.Transfer(comp, STEPControl_StepModelType.STEPControl_AsIs)
        if w.Write(out_path) != IFSelect_RetDone:
            raise BodiesError("Could not write the file with the bodies left out")
        return len(parts), len(keep)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ====================================================================== the two calls
def list_bodies(path, preview=True):
    """({'kind','what','count','bodies'}) for a file; raises BodiesError with a sentence."""
    k = kind_of(path)
    if not k:
        raise BodiesError("Bodies can be listed for mesh files (STL, OBJ, PLY, 3MF, OFF) and CAD files (STEP, IGES, BREP).")
    rows, total = _list_mesh(path, preview) if k == "mesh" else _list_cad(path, preview)
    if total > MAX_BODIES:
        raise BodiesError(f"This file has {total} separate bodies, too many to choose between one by one. Convert it whole.")
    return {"kind": k, "count": total, "bodies": rows}


def filter_file(path, exclude, out_dir, expect_count=None):
    """A copy of `path` with the numbered bodies left out, in `out_dir`. A mesh comes back as .stl, CAD as .step.
    Returns (new_path, total, kept). `expect_count` guards against a file that changed since it was listed."""
    exclude = sorted({int(x) for x in exclude})
    k = kind_of(path)
    if not k:
        raise BodiesError("Bodies can only be left out of mesh and CAD files.")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(str(path)))[0]
    out = os.path.join(out_dir, stem + (".stl" if k == "mesh" else ".step"))
    total, kept = (_filter_mesh if k == "mesh" else _filter_cad)(path, exclude, out)
    if expect_count is not None and int(expect_count) != total:
        try:
            os.remove(out)
        except OSError:
            pass
        raise BodiesError(f"The file has {total} bodies now but {expect_count} when you listed them, so the list is out of date. List the bodies again.")
    if any(x < 1 or x > total for x in exclude):
        raise BodiesError("A body number in the list does not exist in this file. List the bodies again.")
    return out, total, kept


# ====================================================================== plug-ins (0.12.5)
def _hook(plugin, spec):
    mod, _, fn = spec.partition(":")
    return getattr(plugin.module(mod), fn)


def offered(plugin, path=""):
    """Can bodies be chosen for this plug-in? Its own [bodies] hooks, else mesh/CAD inputs (the shared lister)."""
    m = plugin.m
    if m.bodies_own:
        return False
    if m.bodies_list:
        return True
    return any(x in MESH_EXT + CAD_EXT for x in m.inputs) if not path else bool(kind_of(path))


def list_for(plugin, path, preview=True):
    """list_bodies, through the plug-in's own lister when its manifest has one."""
    if plugin is not None and plugin.m.bodies_list:
        try:
            return _hook(plugin, plugin.m.bodies_list)(path, preview=preview)
        except BodiesError:
            raise
        except Exception as e:      # noqa: the sentence is for the user
            raise BodiesError(str(e) or e.__class__.__name__)
    return list_bodies(path, preview)


def filter_for(plugin, path, exclude, out_dir, expect_count=None):
    """filter_file, through the plug-in's own filter when its manifest has one."""
    if plugin is not None and plugin.m.bodies_filter:
        try:
            return _hook(plugin, plugin.m.bodies_filter)(path, exclude, out_dir, expect_count=expect_count)
        except BodiesError:
            raise
        except Exception as e:      # noqa: the sentence is for the user
            raise BodiesError(str(e) or e.__class__.__name__)
    return filter_file(path, exclude, out_dir, expect_count=expect_count)
