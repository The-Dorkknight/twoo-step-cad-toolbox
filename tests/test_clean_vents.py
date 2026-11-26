# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""'Clean vents' option (classic.find_vent_walls): a pocket whose walls wobble by about the tolerance is missed by
the normal flat-face search and found by the vent pass; the faces found before are left as they were."""
import os
import tempfile

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("OCP")

from tostep.plugins.mesh2step import classic as c  # noqa: E402


def _pocket(noise):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.gp import gp_Pnt
    from OCP.StlAPI import StlAPI_Writer
    b = BRepPrimAPI_MakeBox(gp_Pnt(-20, -10, -5), 40, 20, 10).Shape()
    s = BRepPrimAPI_MakeBox(gp_Pnt(-6, -2, 2), 12, 4, 4).Shape()
    cut = BRepAlgoAPI_Cut(b, s).Shape()
    c.mesh_shape(cut, 0.01)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "pocket.stl")
        StlAPI_Writer().Write(cut, p)
        m = trimesh.load(p)
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.8)
    m = trimesh.Trimesh(v, f, process=True)
    V = np.array(m.vertices)
    inner = (np.abs(V[:, 0]) < 6.01) & (np.abs(V[:, 1]) < 2.01) & (V[:, 2] > 1.99) & (V[:, 2] < 4.99)
    V[inner] += np.random.default_rng(0).normal(0, noise, (inner.sum(), 3))
    return trimesh.Trimesh(V, m.faces, process=False)


def test_vent_pass_finds_ragged_pocket():
    ctx = c.MeshCtx(_pocket(0.015))
    prm = c.Params()
    tol = max(0.01, 5e-4 * ctx.diag)
    lab, pl = c.find_planes(ctx, prm, tol, lambda s: None)
    C = ctx.C
    pk = (np.abs(C[:, 0]) < 6.1) & (np.abs(C[:, 1]) < 2.1) & (C[:, 2] > 1.9) & (C[:, 2] < 5)
    assert (lab[pk] >= 0).mean() < 0.5              # the normal search misses the ragged walls
    lab2, pl2, snap = c.find_vent_walls(ctx, prm, tol, lab, pl, lambda s: None)
    assert (lab2[pk] >= 0).mean() > 0.85            # the vent pass takes them (92 % here; a few rim triangles stay)
    assert (lab2[lab >= 0] == lab[lab >= 0]).all()  # nothing found before is changed
    assert snap == pytest.approx(c.VENT_TOL * tol)


def test_vent_pass_leaves_a_cylinder_alone():
    m = trimesh.creation.cylinder(radius=8, height=20, sections=256)
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.8)
    ctx = c.MeshCtx(trimesh.Trimesh(v, f, process=True))
    prm = c.Params()
    tol = max(0.01, 5e-4 * ctx.diag)
    lab, pl = c.find_planes(ctx, prm, tol, lambda s: None)
    lab2, pl2, snap = c.find_vent_walls(ctx, prm, tol, lab, pl, lambda s: None)
    side = np.abs(ctx.N[:, 2]) < 0.5
    assert (lab2[side] >= 0).mean() == pytest.approx((lab[side] >= 0).mean())
