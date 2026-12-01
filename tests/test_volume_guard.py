# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.7) Volume guard and strict outlines, from the Unslice lessons.

    python -m pytest tests/test_volume_guard.py -q
"""
import os
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    import trimesh
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from tostep.plugins.mesh2step import classic, profile2d
    HAVE = True
except ImportError:
    HAVE = False


def kinked_loop(r=4.0, kink=0.3, ang=1.6, n=12):
    """A letter-like hole: two arcs that meet at a small step (a sharp corner), closed by a straight bar."""
    t1 = np.linspace(np.pi, np.pi + ang, n, endpoint=False)
    a = np.c_[r * np.cos(t1), r * np.sin(t1)]
    t2 = np.linspace(np.pi + ang, 2 * np.pi, n, endpoint=False)
    b = np.c_[r * np.cos(t2), r * np.sin(t2)] * (1 + kink / r)
    top = np.c_[np.linspace(r + kink, -r, 2 * n, endpoint=False), np.zeros(2 * n)]
    return np.vstack([a, b, top])


@unittest.skipUnless(HAVE, "needs OCP and trimesh")
class VolumeOff(unittest.TestCase):
    def setUp(self):
        self.mesh = trimesh.creation.box((10, 20, 30))
        self.mesh.apply_translation((5, 10, 15))     # the same place as BRepPrimAPI_MakeBox's box

    def test_right_volume_passes(self):
        self.assertEqual(classic.volume_off(BRepPrimAPI_MakeBox(10, 20, 30).Shape(), self.mesh, 0.02), "")

    def test_too_little_is_caught(self):
        msg = classic.volume_off(BRepPrimAPI_MakeBox(10, 20, 28).Shape(), self.mesh, 0.02)
        self.assertIn("against the mesh", msg)

    def test_within_the_tolerance_band_passes(self):
        # every face 0.01 mm out (inside a 0.02 mm tolerance): about tol x area, allowed
        self.assertEqual(classic.volume_off(BRepPrimAPI_MakeBox(10.02, 20.02, 30.02).Shape(), self.mesh, 0.02), "")

    def test_inside_out_is_caught(self):
        msg = classic.volume_off(BRepPrimAPI_MakeBox(10, 20, 30).Shape().Reversed(), self.mesh, 0.02)
        self.assertIn("inside out", msg)


@unittest.skipUnless(HAVE, "needs OCP and trimesh")
class GuardInAConversion(unittest.TestCase):
    """Force the check to fail (the bad solids it is for are rare and kernel-dependent) and see what each setting does."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.src = os.path.join(self.tmp, "box.stl")
        m = trimesh.creation.box((40, 30, 20))
        m.export(self.src)
        self.real = classic.volume_off
        classic.volume_off = lambda *a: "forced for the test"

    def tearDown(self):
        classic.volume_off = self.real

    def run_with(self, guard):
        prm = classic.Params(mode="surface", volume_guard=guard)
        return classic.convert(self.src, os.path.join(self.tmp, guard + ".step"), prm, log=lambda s: None)

    def test_warn_keeps_the_step_and_says_so(self):
        rep = self.run_with("warn")
        self.assertIn("forced for the test", rep.volume_note)
        self.assertEqual(rep.n_faceted_regions, 0)
        self.assertEqual(rep.n_faces, 6)

    def test_fallback_writes_the_faceted_solid(self):
        rep = self.run_with("fallback")
        self.assertIn("fell back", rep.volume_note)
        self.assertEqual(rep.n_faceted_regions, 1)
        self.assertTrue(rep.is_solid)

    def test_off_does_nothing(self):
        rep = self.run_with("off")
        self.assertEqual(rep.volume_note, "")


@unittest.skipUnless(HAVE, "needs OCP")
class StrictOutlines(unittest.TestCase):
    TOL = 0.035

    def test_kinked_loop_smooth_fit_strays(self):
        L = kinked_loop()
        w = profile2d._smooth_wire("z", L, 0.0, self.TOL, [])
        self.assertIsNotNone(w)
        self.assertGreater(profile2d.wire_follows("z", w, profile2d._clean_loop(L), self.TOL), 0.05)

    def test_true_circles_pass(self):
        for n in (24, 96):          # a coarse 24-gon too: its chords sag 0.085 mm, more than the tolerance
            t = np.linspace(0, 2 * np.pi, n, endpoint=False)
            L = 10 * np.c_[np.cos(t), np.sin(t)]
            w = profile2d._smooth_wire("z", L, 0.0, self.TOL, [])
            self.assertEqual(profile2d.wire_follows("z", w, profile2d._clean_loop(L), self.TOL), 0.0, n)

    def test_strict_face_keeps_straight_segments(self):
        L = kinked_loop()
        ol = profile2d.Outline(outer=L, holes=[])
        notes = []
        profile2d._face("z", ol, 0.0, self.TOL, ol, smooth=True, notes=notes, strict=True)
        self.assertTrue(any("straight segments" in n for n in notes), notes)
        notes = []
        profile2d._face("z", ol, 0.0, self.TOL, ol, smooth=True, notes=notes, strict=False)
        self.assertFalse(any("straight segments" in n for n in notes), notes)


if __name__ == "__main__":
    unittest.main()
