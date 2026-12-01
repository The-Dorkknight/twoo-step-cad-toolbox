# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.11.5 batch B (TODO B1; docs/research/SLAB_ROUTE.md): the slab route, and the hole-winding fix it found in
profile2d._face."""
import math

import numpy as np
import pytest
import trimesh

from tostep.plugins.mesh2step import slabs, profile2d


def _cad_stl(shape, path, segs=64):
    """As a CAD exporter writes it: each full circle in `segs` facets."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    BRepTools.Clean_s(shape)
    BRepMesh_IncrementalMesh(shape, 1.0, False, 2 * math.pi / segs, True)
    V, F, off = [], [], 0
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        tr = loc.Transformation()
        pts = [tri.Node(i).Transformed(tr) for i in range(1, tri.NbNodes() + 1)]
        V.extend([[p.X(), p.Y(), p.Z()] for p in pts])
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            t = [a - 1 + off, b - 1 + off, c - 1 + off]
            F.append(t[::-1] if f.Orientation() == TopAbs_REVERSED else t)
        off += len(pts)
        ex.Next()
    trimesh.Trimesh(np.array(V), np.array(F), process=True).export(path)
    return path


def _block_with_hole():
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.gp import gp_Pnt, gp_Ax2, gp_Dir
    b = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 30, 20, 10).Shape()
    h = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(15, 10, -1), gp_Dir(0, 0, 1)), 4, 12).Shape()
    return BRepAlgoAPI_Cut(b, h).Shape()


def _stepped_with_holes():
    """An L profile pushed along x (two tiers), a hole in the low tier, a hole through the tall tier with a
    counterbore on top: three slabs."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeCylinder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.gp import gp_Pnt, gp_Vec, gp_Ax2, gp_Dir
    pg = BRepBuilderAPI_MakePolygon()
    for y, z in ((0, 0), (30, 0), (30, 14), (20, 14), (20, 6), (0, 6)):
        pg.Add(gp_Pnt(0, y, z))
    pg.Close()
    s = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(pg.Wire()).Face(), gp_Vec(40, 0, 0)).Shape()
    for x, y, z0, r, h in ((8, 8, -1, 2.5, 20), (20, 25, -1, 2.5, 20), (20, 25, 11, 4, 5)):
        s = BRepAlgoAPI_Cut(s, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r, h).Shape()).Shape()
    return s


def test_block_with_hole_is_one_slab(tmp_path):
    src = _cad_stl(_block_with_hole(), str(tmp_path / "block.stl"))
    rep = slabs.try_convert(src, str(tmp_path / "block.step"), {"mode": "surface"})
    assert rep is not None and rep.is_solid and rep.is_valid
    assert rep.n_faces == 7 and rep.n_planes == 6 and rep.n_primitives == 1        # the hole is a true cylinder
    assert abs(rep.step_volume - (6000 - math.pi * 16 * 10)) < 0.5
    assert rep.max_dev <= rep.tol


def test_stepped_part_three_slabs_merge_back(tmp_path):
    src = _cad_stl(_stepped_with_holes(), str(tmp_path / "step.stl"), segs=24)
    logs = []
    rep = slabs.try_convert(src, str(tmp_path / "step.step"), {"mode": "surface"}, log=logs.append)
    assert rep is not None and rep.is_solid and rep.is_valid
    assert any("3 slab(s)" in ln for ln in logs)
    assert rep.n_faces <= 13 and rep.n_nurbs == 0                                  # side walls merged across slabs


@pytest.mark.parametrize("make", ["sphere", "fillet"])
def test_not_for_curved_or_tilted_parts(tmp_path, make):
    if make == "sphere":
        m = trimesh.creation.icosphere(3, radius=10)
    else:
        m = trimesh.creation.box((20, 20, 10))
        top = m.vertices[:, 2] > 0
        m.vertices[top, :2] *= 0.9                                              # tapered both ways: no prism axis
    src = str(tmp_path / f"{make}.stl")
    m.export(src)
    assert slabs.try_convert(src, str(tmp_path / "x.step"), {"mode": "surface"}) is None
    with pytest.raises(slabs.NotSlabs):
        slabs.pick_axis(m)


def test_switch_off(tmp_path, monkeypatch):
    src = _cad_stl(_block_with_hole(), str(tmp_path / "block.stl"))
    assert slabs.try_convert(src, str(tmp_path / "a.step"), {"mode": "surface", "slabs": False}) is None
    monkeypatch.setenv("TOSTEP_SLABS", "0")
    assert slabs.try_convert(src, str(tmp_path / "b.step"), {"mode": "surface"}) is None


def test_profile_face_with_holes_has_the_right_area(tmp_path):
    """Found while building the slab route: profile2d._face wound every hole like an outline, so the face measured
    outline + holes and failed the geometry check."""
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepCheck import BRepCheck_Analyzer
    src = _cad_stl(_block_with_hole(), str(tmp_path / "block.stl"))
    m = trimesh.load(src)
    g = profile2d.section(m, "z", 5.0)
    for smooth in (False, True):
        f = profile2d._face("z", profile2d.outlines_from(g, 0.005)[0], 5.0, 0.02,
                            profile2d.outlines_from(g, 0.0)[0], smooth=smooth)
        p = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, p)
        assert abs(p.Mass() - g.area) < 0.01 * g.area
        assert BRepCheck_Analyzer(f).IsValid()
