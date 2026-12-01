# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""CAD to STEP: read IGES, BREP or a wrapped STEP, repair it, sew surfaces into a solid, write STEP (mm).

OpenCASCADE reads IGES, BREP and STEP. It does not read SAT, Parasolid (.x_t, .x_b), JT, CATIA, SolidWorks, Inventor or
Fusion files: those are proprietary and need their makers' kernels; export STEP or IGES from the program that made them."""
from __future__ import annotations

import gzip
import os
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass, field

from tostep.core.job import UserError

EXTRA = "These need their maker's program: save STEP or IGES from it first."
UNREADABLE = (".sat", ".x_t", ".x_b", ".xmt_txt", ".jt", ".prt", ".sldprt", ".ipt", ".catpart", ".f3d", ".3dm", ".dwg")


@dataclass
class CadReport:
    ok: bool = False
    out_path: str = ""
    kind: str = ""
    faces: int = 0
    shells: int = 0
    solids: int = 0
    free_faces: int = 0
    volume: float = 0.0
    valid: bool = False
    seconds: float = 0.0
    notes: list = field(default_factory=list)

    def summary(self):
        s = [f"Read as {self.kind}.   Faces: {self.faces}   Shells: {self.shells}   Solids: {self.solids}"
             + (f"   Loose faces: {self.free_faces}" if self.free_faces else ""),
             f"Closed solid: {'yes' if self.solids else 'no'}   geometry check: {'valid' if self.valid else 'NOT valid'}"
             + (f"   Volume: {self.volume:.4g} mm³" if self.solids else ""),
             f"Time: {self.seconds:.1f} s"]
        s += [f"  Note: {n}" for n in self.notes]
        return "\n".join(s)


def _sniff(path):
    """'iges' | 'brep' | 'step' by content, falling back to the name."""
    with open(path, "rb") as f:
        head = f.read(4096)
    text = head.decode("latin-1", "ignore")
    if "ISO-10303-21" in text.upper():
        return "step"
    if text.startswith("DBRep_DrawableShape") or text.startswith("CASCADE Topology"):
        return "brep"
    lines = text.splitlines()
    if lines and len(lines[0]) >= 80 and lines[0][72:73] in ("S", "s") and any(l[72:73] == "G" for l in lines[:6] if len(l) > 72):
        return "iges"
    ext = os.path.splitext(path)[1].lower()
    return {".igs": "iges", ".iges": "iges", ".brep": "brep", ".brp": "brep"}.get(ext, "step")


def _unwrap(src, tmpdir, notes):
    """The real file inside a .stpz or .gz, else the file itself."""
    low = src.lower()
    if low.endswith(".gz"):
        out = os.path.join(tmpdir, os.path.basename(src)[:-3] or "inner")
        with gzip.open(src, "rb") as a, open(out, "wb") as b:
            shutil.copyfileobj(a, b)
        notes.append("unpacked a gzip file")
        return out
    if low.endswith(".stpz") or zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if n.lower().endswith((".stp", ".step", ".p21", ".igs", ".iges", ".brep"))]
            if not names:
                raise UserError("That zip file holds no STEP, IGES or BREP file")
            out = z.extract(names[0], tmpdir)
        notes.append(f"unpacked {names[0]} from a zip")
        return out
    return src


def _read(path, kind, log, notes):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.Interface import Interface_Static
    if kind == "brep":
        from OCP.BRep import BRep_Builder
        from OCP.BRepTools import BRepTools
        from OCP.TopoDS import TopoDS_Shape
        shape, b = TopoDS_Shape(), BRep_Builder()
        if not BRepTools.Read_s(shape, path, b):
            raise UserError("Could not read that BREP file")
        return shape
    if kind == "iges":
        from OCP.IGESControl import IGESControl_Reader
        Interface_Static.SetCVal_s("read.iges.unit", "MM")          # whatever unit the file states, in millimetres
        Interface_Static.SetIVal_s("read.iges.bspline.approxd1.mode", 0)
        r = IGESControl_Reader()
        if r.ReadFile(path) != IFSelect_RetDone:
            raise UserError("Could not read that IGES file (is it really IGES?)")
        r.TransferRoots()
        shape = r.OneShape()
        if shape.IsNull():
            raise UserError("The IGES file holds nothing OpenCASCADE can turn into geometry (curves or notes only?)")
        return shape
    from OCP.STEPControl import STEPControl_Reader
    Interface_Static.SetCVal_s("xstep.cascade.unit", "MM")
    r = STEPControl_Reader()
    if r.ReadFile(path) != IFSelect_RetDone:
        raise UserError("Could not read that STEP file")
    r.TransferRoots()
    shape = r.OneShape()
    if shape.IsNull():
        raise UserError("The STEP file holds no geometry")
    return shape


def _count(shape):
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    out = []
    for t in (TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID):
        e, n = TopExp_Explorer(shape, t), 0
        while e.More():
            n += 1
            e.Next()
        out.append(n)
    return out


def _loose_faces(shape):
    """Faces that are not inside any shell."""
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    n = 0
    e = TopExp_Explorer(shape, TopAbs_FACE, TopAbs_SHELL)       # faces not inside a shell
    while e.More():
        n += 1
        e.Next()
    return n


def _repair(shape, log, notes):
    from OCP.ShapeFix import ShapeFix_Shape
    f = ShapeFix_Shape(shape)
    f.Perform()
    return f.Shape()


def _sew(shape, tol, log, notes):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    s = BRepBuilderAPI_Sewing(tol)
    s.Add(shape)
    s.Perform()
    out = s.SewedShape()
    free = s.NbFreeEdges()
    if free:
        notes.append(f"{free} free edge(s) left after sewing: the surface is not closed; try a larger sew tolerance")
    return out, free


def _solidify(shape, log, notes):
    """Shells that close up become solids; a solid facing the wrong way is turned round."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Compound
    if shape.ShapeType() == TopAbs_SOLID:
        return shape
    comp, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(comp)
    n = 0
    e = TopExp_Explorer(shape, TopAbs_SHELL)
    while e.More():
        sh = TopoDS.Shell(e.Current())
        fx = ShapeFix_Solid()
        so = fx.SolidFromShell(sh)
        if so is not None and not so.IsNull() and BRepCheck_Analyzer(so).IsValid():
            b.Add(comp, so)
            n += 1
        e.Next()
    e = TopExp_Explorer(shape, TopAbs_SOLID)
    while e.More():
        b.Add(comp, e.Current())
        n += 1
        e.Next()
    if n:
        notes.append(f"{n} closed shell(s) made into solid(s)")
        return comp
    return shape


def convert(src, dst, make_solid=True, repair=True, sew_tol=0.01, log=None, progress=None):
    log = log or (lambda s: None)
    progress = progress or (lambda f: None)
    t0 = time.time()
    src, dst = str(src), str(dst)
    ext = os.path.splitext(src)[1].lower()
    if ext in UNREADABLE:
        raise UserError(f"{ext} is a proprietary format OpenCASCADE cannot read. " + EXTRA)
    rep = CadReport(out_path=dst)
    tmpdir = tempfile.mkdtemp(prefix="cad2step_")
    try:
        path = _unwrap(src, tmpdir, rep.notes)
        rep.kind = {"iges": "IGES", "brep": "OpenCASCADE BREP", "step": "STEP"}[_sniff(path)]
        kind = _sniff(path)
        log(f"Reading {rep.kind}…")
        progress(0.1)
        shape = _read(path, kind, log, rep.notes)
        f0, sh0, so0 = _count(shape)
        log(f"  {f0} face(s), {sh0} shell(s), {so0} solid(s)")
        progress(0.4)
        if repair:
            log("Repairing…")
            shape = _repair(shape, log, rep.notes)
        progress(0.6)
        if make_solid and so0 == 0 and f0 > 0:
            log(f"Sewing surfaces (tolerance {sew_tol:g} mm)…")
            shape, free = _sew(shape, sew_tol, log, rep.notes)
            shape = _solidify(shape, log, rep.notes)
        progress(0.8)
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        rep.faces, rep.shells, rep.solids = _count(shape)
        rep.free_faces = _loose_faces(shape)
        rep.valid = bool(BRepCheck_Analyzer(shape).IsValid())
        if rep.solids:
            g = GProp_GProps()
            BRepGProp.VolumeProperties_s(shape, g)
            rep.volume = abs(g.Mass())
        if not rep.solids:
            rep.notes.append("No solid was made: this is a surface model (it opens in CAD programs as sheets, and cannot be 3D printed as it is)")
        if not rep.valid:
            rep.notes.append("OpenCASCADE's geometry check is not satisfied; the file is written anyway")
        from tostep.plugins.mesh2step import classic
        classic.write_step(shape, dst, hollow=False)
        rep.ok = True
        progress(1.0)
        rep.seconds = time.time() - t0
        return rep
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
