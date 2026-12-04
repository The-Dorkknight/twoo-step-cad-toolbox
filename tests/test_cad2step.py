# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""CAD to STEP (0.12.0): IGES, BREP and wrapped STEP files become a clean STEP solid."""
import gzip
import os
import tempfile
import zipfile

import pytest

from tostep.core.job import UserError
from tostep.plugins.cad2step import cad2step


@pytest.fixture(scope="module")
def parts():
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.IGESControl import IGESControl_Writer
    from OCP.Interface import Interface_Static
    from tostep.plugins.mesh2step import classic
    d = tempfile.mkdtemp()
    box = BRepPrimAPI_MakeBox(40, 30, 20).Shape()
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20, 15, -1), gp_Dir(0, 0, 1)), 6, 30).Shape()
    s = BRepAlgoAPI_Cut(box, cyl).Shape()
    for mode, name in ((1, "solid"), (0, "surf")):
        Interface_Static.SetIVal_s("write.iges.brep.mode", mode)
        w = IGESControl_Writer("MM", mode)
        w.AddShape(s)
        w.ComputeModel()
        w.Write(os.path.join(d, name + ".igs"))
    BRepTools.Write_s(s, os.path.join(d, "p.brep"))
    classic.write_step(s, os.path.join(d, "p.step"), hollow=False)
    data = open(os.path.join(d, "p.step"), "rb").read()
    gzip.open(os.path.join(d, "p.stp.gz"), "wb").write(data)
    zipfile.ZipFile(os.path.join(d, "p.stpz"), "w").writestr("p.stp", data)
    return d


@pytest.mark.parametrize("name", ["solid.igs", "surf.igs", "p.brep", "p.step", "p.stp.gz", "p.stpz"])
def test_each_format_gives_a_valid_solid_of_the_same_volume(parts, name):
    out = os.path.join(parts, "o_" + name + ".step")
    rep = cad2step.convert(os.path.join(parts, name), out)
    assert rep.ok and rep.solids == 1 and rep.valid
    assert rep.volume == pytest.approx(40 * 30 * 20 - 3.14159265 * 36 * 20, rel=2e-3)
    assert os.path.getsize(out) > 500


def test_surfaces_stay_surfaces_when_asked(parts):
    rep = cad2step.convert(os.path.join(parts, "surf.igs"), os.path.join(parts, "o_ns.step"), make_solid=False)
    assert rep.ok and rep.solids == 0 and any("surface model" in n for n in rep.notes)


def test_proprietary_formats_get_a_plain_refusal(parts):
    for ext in (".sat", ".x_t", ".sldprt", ".f3d"):
        with pytest.raises(UserError):
            cad2step.convert("x" + ext, os.path.join(parts, "o.step"))


def test_garbage_is_a_user_error(parts):
    bad = os.path.join(parts, "bad.igs")
    open(bad, "w").write("this is not iges\n")
    with pytest.raises(UserError):
        cad2step.convert(bad, os.path.join(parts, "o.step"))


def test_plugin_is_registered():
    from tostep.core import registry
    p = registry.discover().get("cad2step")
    assert p is not None and ".igs" in p.m.inputs


# ---- OpenSCAD folder search (0.12.1): the "I have it" button
def test_openscad_search_finds_a_deep_copy_and_ignores_junk(tmp_path, monkeypatch):
    from tostep.plugins.scad2step import scad2step_core as c
    monkeypatch.setattr(c, "save_settings", lambda **kw: None)       # never touch the real settings file
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    assert c.search_folder(str(tmp_path))["found"] is False
    (deep / "openscad.txt").write_text("not a program")
    assert c.search_folder(str(tmp_path))["found"] is False
    exe = deep / "OpenSCAD-2021.01.x86_64.AppImage"
    exe.write_text('#!/bin/sh\necho "OpenSCAD version 2021.01"\n')   # arrives without its x bit, as from a zip
    import sys
    if not sys.platform.startswith(("win", "darwin")):
        r = c.search_folder(str(tmp_path))
        assert r["found"] and r["path"] == str(exe)


def test_openscad_search_does_not_walk_into_app_bundles(tmp_path, monkeypatch):
    from tostep.plugins.scad2step import scad2step_core as c
    monkeypatch.setattr(c, "save_settings", lambda **kw: None)
    inner = tmp_path / "Other.app" / "Contents" / "MacOS"
    inner.mkdir(parents=True)
    (inner / "openscad").write_text('#!/bin/sh\necho "OpenSCAD version 1"\n')
    assert c.search_folder(str(tmp_path))["found"] is False


def test_app_folder_is_the_one_with_run_tostep():
    from tostep.plugins.scad2step import scad2step_core as c
    assert os.path.exists(os.path.join(c.app_folder(), "run_tostep.py"))
