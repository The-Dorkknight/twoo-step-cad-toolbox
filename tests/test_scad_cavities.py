# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) Inside surfaces in the OpenSCAD converter (docs/research/CAVITIES_AND_CAD_SEAMS.md section 3).

CSG cavities (difference) were always exact. A polyhedron (or a mesh OpenSCAD renders, such as an imported STL) with a
sealed cavity came out as two solids, the cavity filled (+67 %), and specks left inside (as TinkerCAD exports can have)
became solids of their own. These are hand-written .csg files, so OpenSCAD itself is not needed."""
import os
import sys
import tempfile
import unittest

import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.plugins.scad2step import scad2step_core as sc  # noqa: E402
from tostep.plugins.mesh2step import classic as c  # noqa: E402
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID  # noqa: E402


def _poly(m):
    P = ",".join("[%.6f,%.6f,%.6f]" % tuple(v) for v in m.vertices)
    F = ",".join("[%d,%d,%d]" % (f[2], f[1], f[0]) for f in m.faces)      # OpenSCAD: clockwise seen from outside
    return f"polyhedron(points = [{P}], faces = [{F}], convexity = 4);\n"


def _box(size, at=(0, 0, 0), inward=False):
    m = trimesh.creation.box(extents=size).apply_translation(at)
    if inward:
        m.invert()
    return m


def _run(csg):
    d = tempfile.mkdtemp()
    src, out = os.path.join(d, "part.csg"), os.path.join(d, "part.step")
    open(src, "w").write(csg)
    lines = []
    sc.convert(src, out, sc.ScadParams(verify=False), log=lines.append)
    r = c.read_step(out)
    sol = list(c._explore(r, TopAbs_SOLID))
    return len(sol), [sum(1 for _ in c._explore(s, TopAbs_SHELL)) for s in sol], c._volume(r), "\n".join(lines)


class ScadCavities(unittest.TestCase):
    def test_difference_makes_a_cavity(self):
        n, shells, v, _ = _run("difference() {\n cube(size = [40, 30, 20], center = true);\n"
                               " cube(size = [30, 20, 10], center = true);\n}\n")
        self.assertEqual((n, shells), (1, [2]))
        self.assertAlmostEqual(v, 18000.0, places=2)

    def test_a_polyhedron_cavity_is_cut_out(self):
        m = trimesh.util.concatenate([_box([40, 30, 20]), _box([30, 20, 10], inward=True)])
        n, shells, v, log = _run(_poly(m))
        self.assertEqual((n, shells), (1, [2]))
        self.assertAlmostEqual(v, 18000.0, places=2)
        self.assertIn("sealed cavity", log)

    def test_a_cavity_facing_the_wrong_way_is_still_a_cavity(self):
        m = trimesh.util.concatenate([_box([40, 30, 20]), _box([30, 20, 10])])
        n, shells, v, log = _run(_poly(m))
        self.assertEqual((n, shells), (1, [2]))
        self.assertAlmostEqual(v, 18000.0, places=2)
        self.assertIn("wrong way", log)

    def test_specks_inside_are_absorbed(self):
        m = trimesh.util.concatenate([_box([40, 30, 20]), _box([0.3, 0.3, 0.3], (5, 3, 2)),
                                      _box([0.2, 0.2, 0.2], (-8, -4, 1))])
        n, shells, v, _ = _run(_poly(m))
        self.assertEqual((n, shells), (1, [1]))
        self.assertAlmostEqual(v, 24000.0, places=2)


if __name__ == "__main__":
    unittest.main()
