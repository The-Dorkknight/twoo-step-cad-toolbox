# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) Sealed cavities (voids.py): a closed surface inside another is a cavity, not a second solid.
Before: a hollow box came out as two solids (outer box and its cavity, filled in: +67 % volume)."""
import os
import sys
import tempfile
import unittest

import numpy as np
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from OCP.BRep import BRep_Builder  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere  # noqa: E402
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID  # noqa: E402
from OCP.TopoDS import TopoDS_Compound  # noqa: E402
from OCP.gp import gp_Pnt  # noqa: E402

from tostep.plugins.mesh2step import classic as c, voids  # noqa: E402


def _comp(*shapes):
    b = BRep_Builder()
    comp = TopoDS_Compound()
    b.MakeCompound(comp)
    for s in shapes:
        b.Add(comp, s)
    return comp


def _count(shape):
    sol = list(c._explore(shape, TopAbs_SOLID))
    return len(sol), [sum(1 for _ in c._explore(s, TopAbs_SHELL)) for s in sol]


class Voids(unittest.TestCase):
    def test_a_box_inside_a_box_is_a_cavity(self):
        r = voids.make_hollow(_comp(BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 40, 30, 20).Shape(),
                                    BRepPrimAPI_MakeBox(gp_Pnt(5, 5, 5), 30, 20, 10).Shape()))
        self.assertEqual(_count(r), (1, [2]))
        self.assertAlmostEqual(c._volume(r), 40 * 30 * 20 - 30 * 20 * 10, places=3)

    def test_a_rattle_keeps_its_ball(self):
        # outer box, a cavity in it, a ball inside the cavity: the ball is material again (nesting depth 2)
        r = voids.make_hollow(_comp(BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 40, 40, 40).Shape(),
                                    BRepPrimAPI_MakeBox(gp_Pnt(5, 5, 5), 30, 30, 30).Shape(),
                                    BRepPrimAPI_MakeSphere(gp_Pnt(20, 20, 20), 5).Shape()))
        n, shells = _count(r)
        self.assertEqual(n, 2)
        self.assertEqual(sorted(shells), [1, 2])
        want = 40 ** 3 - 30 ** 3 + 4 / 3 * np.pi * 5 ** 3
        self.assertAlmostEqual(c._volume(r) / want, 1.0, places=3)

    def test_parts_side_by_side_stay_separate(self):
        a = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 10, 10, 10).Shape()
        b = BRepPrimAPI_MakeBox(gp_Pnt(20, 0, 0), 10, 10, 10).Shape()
        comp = _comp(a, b)
        self.assertIs(voids.make_hollow(comp), comp)

    def test_a_hollow_box_mesh_converts_to_one_hollow_solid(self):
        outer = trimesh.creation.box(extents=[40, 30, 20])
        inner = trimesh.creation.box(extents=[30, 20, 10])
        inner.invert()
        d = tempfile.mkdtemp()
        src, out = os.path.join(d, "hollow.stl"), os.path.join(d, "hollow.step")
        trimesh.util.concatenate([outer, inner]).export(src)
        c.convert(src, out, c.Params(), log=lambda s: None)
        r = c.read_step(out)
        self.assertEqual(_count(r), (1, [2]))
        self.assertAlmostEqual(c._volume(r), 18000.0, places=1)


if __name__ == "__main__":
    unittest.main()
