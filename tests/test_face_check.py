# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) The face check's area test allows the face's perimeter times the tolerance (FACET_CLEANUP.md section 1).
On the author's S99 tip piece the plain 15 % rule threw out 182 small, correct faces (median 0.68 mm², off by 17 to 42 %:
the boundary is fitted only to the tolerance), and every one became triangles."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon  # noqa: E402
from OCP.gp import gp_Pnt  # noqa: E402

from tostep.plugins.mesh2step import classic as c  # noqa: E402


def _rect(w, h):
    p = BRepBuilderAPI_MakePolygon(gp_Pnt(0, 0, 0), gp_Pnt(w, 0, 0), gp_Pnt(w, h, 0), gp_Pnt(0, h, 0), True)
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


class AreaCheck(unittest.TestCase):
    def test_a_small_face_within_its_edge_tolerance_passes(self):
        f = _rect(1.0, 0.6)                    # 0.6 mm²; the mesh patch it replaces: 0.75 mm² (25 % more)
        self.assertFalse(c._face_ok(f, 0.75))
        self.assertTrue(c._face_ok(f, 0.75, tol=0.08))      # perimeter 3.2 mm x 0.08 mm = 0.256 mm² allowed

    def test_a_gross_mistake_is_still_caught(self):
        f = _rect(10.0, 10.0)                  # 100 mm² where the mesh has 50 mm²
        self.assertFalse(c._face_ok(f, 50.0, tol=0.08))
        f = _rect(1.0, 0.6)                    # and a tiny face three times too big
        self.assertFalse(c._face_ok(f, 0.2, tol=0.08))


if __name__ == "__main__":
    unittest.main()
