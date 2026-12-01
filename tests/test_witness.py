# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.11.5 batch C (TODO C1; docs/research/CYLINDER_WITNESS.md): round walls witnessed by cross-sections before
Classic's flat-face search."""
import numpy as np
import pytest
import trimesh

from tostep.plugins.mesh2step import classic, witness
from test_slabs import _cad_stl, _block_with_hole


def _ctx(m):
    ctx = classic.MeshCtx(m)
    return ctx, max(0.01, 5e-4 * ctx.diag)


def test_hole_wall_is_witnessed(tmp_path):
    m = trimesh.load(_cad_stl(_block_with_hole(), str(tmp_path / "b.stl")))
    ctx, tol = _ctx(m)
    mask, found = witness.find(ctx, tol)
    assert len(found) == 1
    k, c3, r, n = found[0]
    assert k == 2 and abs(r - 4) < tol and abs(c3[0] - 15) < tol and abs(c3[1] - 10) < tol
    assert n == int(mask.sum()) >= 64


@pytest.mark.parametrize("sub", [2, 3])
def test_sphere_is_not_a_cylinder(sub):
    """A sphere has a band of facets within tol of each section circle, but too short along the axis to count."""
    ctx, tol = _ctx(trimesh.creation.icosphere(sub, radius=10))
    assert witness.find(ctx, tol)[1] == []


def test_classic_block_with_hole(tmp_path):
    src = _cad_stl(_block_with_hole(), str(tmp_path / "b.stl"))
    off = classic.convert(src, str(tmp_path / "off.step"), classic.Params(cyl_witness=False))
    logs = []
    on = classic.convert(src, str(tmp_path / "on.step"), classic.Params(), log=logs.append)
    assert any("witnessed by sections" in ln for ln in logs)
    assert on.is_solid and on.is_valid and on.max_dev <= on.tol
    assert on.n_faces == 7 and on.n_nurbs == 0 and on.n_faces < off.n_faces


def test_cylinder(tmp_path):
    src = str(tmp_path / "c.stl")
    trimesh.creation.cylinder(radius=10, height=30, sections=64).export(src)
    rep = classic.convert(src, str(tmp_path / "c.step"), classic.Params())
    assert rep.is_solid and rep.n_faces == 3


def test_switches(tmp_path, monkeypatch):
    m = trimesh.creation.cylinder(radius=10, height=30, sections=64)
    ctx, tol = _ctx(m)
    logs = []
    assert witness.claim(ctx, classic.Params(cyl_witness=False), tol, logs.append) == 0
    monkeypatch.setenv("TOSTEP_CYL_WITNESS", "0")
    assert witness.claim(ctx, classic.Params(), tol, logs.append) == 0
    monkeypatch.delenv("TOSTEP_CYL_WITNESS")
    ctx.m.metadata["scan_noisy"] = True                                             # never on scans
    assert witness.claim(ctx, classic.Params(), tol, logs.append) == 0
    assert logs == []


def test_page_and_cli_reach_params():
    import argparse
    from tostep.plugins import mesh2step
    from tostep.plugins.mesh2step import cli
    d = mesh2step.build_params(mesh2step.coerce({}), 1.0)
    assert d.cyl_witness and d.slabs
    p = mesh2step.build_params(mesh2step.coerce({"cyl_witness": False, "slabs": False}), 1.0)
    assert not p.cyl_witness and not p.slabs
    ap = argparse.ArgumentParser()
    cli.add_arguments(ap)
    a = ap.parse_args(["--no-cyl-witness", "--no-slabs"])
    kw = cli.params_from_args(a, "x.step")
    assert kw["cyl_witness"] is False and kw["slabs"] is False


def test_wall_blending_into_a_round_is_left_alone():
    """The knob's base wall runs tangentially into a revolved round: claiming it sent the knob from 69 to 1,021
    faces (the face builder could not join the cylinder to the round), so a wall must end at sharp edges."""
    m = trimesh.load("tests/data/knob_plain.stl")
    ctx, tol = _ctx(m)
    assert witness.find(ctx, tol, crease=22.0)[1] == []
