# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.6) The 3D preview calls a three-sided flat face a kept facet only when it sits in a patch of them.

Reported: the recessed triangle inside the "4" of overhang test.3mf showed as a dark facet in the preview,
though the STEP had no faceted regions (it was one designed flat face)."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from OCP.gp import gp_Pnt, gp_Vec
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    HAVE_OCP = True
except ImportError:
    HAVE_OCP = False


def _tri_face(a, b, c):
    poly = BRepBuilderAPI_MakePolygon(gp_Pnt(*a), gp_Pnt(*b), gp_Pnt(*c), True)
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()


def _write(shape, path):
    w = STEPControl_Writer()
    w.Transfer(shape, STEPControl_AsIs)
    w.Write(path)


@unittest.skipUnless(HAVE_OCP, "needs OCP")
class FacetColour(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_triangular_prism_caps_are_flat(self):
        prism = BRepPrimAPI_MakePrism(_tri_face((0, 0, 0), (10, 0, 0), (0, 8, 0)), gp_Vec(0, 0, 5)).Shape()
        p = os.path.join(self.tmp, "prism.step")
        _write(prism, p)
        from tostep.core import preview3d
        c = preview3d.step_preview(p)["counts"]
        self.assertEqual(c["facet"], 0, c)
        self.assertEqual(c["plane"], 5, c)

    def test_patch_of_triangles_is_facets(self):
        pts = [(0, 0, 0), (10, 0, 0), (0, 10, 0), (0, 0, 10)]
        sew = BRepBuilderAPI_Sewing(1e-6)
        for i, j, k in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)):
            sew.Add(_tri_face(pts[i], pts[j], pts[k]))
        sew.Perform()
        p = os.path.join(self.tmp, "tet.step")
        _write(sew.SewedShape(), p)
        from tostep.core import preview3d
        c = preview3d.step_preview(p)["counts"]
        self.assertEqual(c["facet"], 4, c)


if __name__ == "__main__":
    unittest.main()
