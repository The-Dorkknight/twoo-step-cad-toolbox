# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.12.3: STL output and leaving bodies out. Uses a .csg file, so no OpenSCAD is needed."""
import os
import struct

import numpy as np
import pytest

from tostep.plugins.scad2step import scad2step_core as c

CSG = """group() {
 multmatrix([[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]) {
  cube(size = [10, 10, 5], center = false);
 }
 multmatrix([[1,0,0,30],[0,1,0,0],[0,0,1,0],[0,0,0,1]]) {
  cylinder($fn = 48, h = 8, r1 = 4, r2 = 4, center = false);
 }
 multmatrix([[1,0,0,60],[0,1,0,0],[0,0,1,0],[0,0,0,1]]) {
  sphere($fn = 32, r = 5);
 }
}
"""


@pytest.fixture()
def model(tmp_path):
    p = tmp_path / "three.csg"
    p.write_text(CSG)
    return str(p)


def read_stl(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[80:84])[0]
    assert len(b) == 84 + 50 * n, "binary STL expected"
    a = np.frombuffer(b[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n)
    return a["v"].astype(float)


def watertight(T):
    V = np.round(T.reshape(-1, 3), 5)
    _, inv = np.unique(V, axis=0, return_inverse=True)
    E = {}
    for t in inv.reshape(-1, 3):
        for i in range(3):
            e = (t[i], t[(i + 1) % 3])
            E[e] = E.get(e, 0) + 1
    return all(E.get((b, a), 0) == n for (a, b), n in E.items())


def test_bodies_are_listed_left_to_right_with_a_preview(model):
    rows = c.scan_bodies(model, c.ScadParams(verify=False))
    assert [r["n"] for r in rows] == [1, 2, 3]
    assert [r["origin"][0] for r in rows] == sorted(r["origin"][0] for r in rows)
    assert abs(rows[0]["size"][0] - 10) < 1e-6 and rows[0]["volume"] == pytest.approx(500, rel=1e-6)
    assert all(r["n_tris"] > 0 and r["tris"] for r in rows)


def test_stl_is_written_closed_and_the_right_size(model, tmp_path):
    out = str(tmp_path / "o.step")
    rep = c.convert(model, out, c.ScadParams(verify=False, formats=("step", "stl")))
    assert rep.stl_path.endswith("o.stl") and os.path.exists(rep.stl_path) and os.path.exists(out)
    T = read_stl(rep.stl_path)
    assert len(T) == rep.stl_triangles and watertight(T)
    assert T.reshape(-1, 3).min(0)[0] == pytest.approx(0, abs=1e-5) and T.reshape(-1, 3).max(0)[0] == pytest.approx(65, abs=0.05)


def test_finer_quality_gives_more_triangles(model, tmp_path):
    n = {}
    for q in ("draft", "fine"):
        n[q] = c.convert(model, str(tmp_path / (q + ".step")), c.ScadParams(verify=False, formats=("stl",), stl_quality=q)).stl_triangles
    assert n["fine"] > 3 * n["draft"]


def test_left_out_bodies_are_gone_from_step_and_stl(model, tmp_path):
    out = str(tmp_path / "o.step")
    rep = c.convert(model, out, c.ScadParams(verify=False, formats=("step", "stl"), exclude=(2,)))
    assert rep.excluded == [2] and rep.n_bodies == 3 and rep.n_solids == 2
    T = read_stl(rep.stl_path).reshape(-1, 3)
    assert not np.any((T[:, 0] > 25) & (T[:, 0] < 35) & (T[:, 2] > 6))      # the 8 mm tall cylinder (x 26..34) is not there
    assert abs(rep.step_volume - (500 + 4 / 3 * np.pi * 125)) / 700 < 0.02


def test_every_body_left_out_is_a_plain_message(model, tmp_path):
    with pytest.raises(c.ScadError, match="Every body"):
        c.convert(model, str(tmp_path / "o.step"), c.ScadParams(verify=False, exclude=(1, 2, 3)))


def test_choosing_then_converting_builds_once(model, tmp_path, monkeypatch):
    cache = str(tmp_path / "cache")
    prm = c.ScadParams(verify=False, cache_dir=cache)
    c.scan_bodies(model, prm)
    calls = []
    real = c.parse_csg
    monkeypatch.setattr(c, "parse_csg", lambda t: calls.append(1) or real(t))
    rep = c.convert(model, str(tmp_path / "o.step"), c.ScadParams(verify=False, cache_dir=cache, exclude=(3,)))
    assert calls == [] and rep.n_solids == 2
    os.utime(model, None)                                     # touching the model invalidates the cache
    os.utime(model, (os.path.getatime(model), os.path.getmtime(model) + 5))
    c.convert(model, str(tmp_path / "o2.step"), c.ScadParams(verify=False, cache_dir=cache))
    assert calls == [1]
