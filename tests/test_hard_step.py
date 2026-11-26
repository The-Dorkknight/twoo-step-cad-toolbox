# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) A piece stuck inside one step is stopped from outside and converted again as an exact faceted solid
(S99, 24 November 2026: OpenCASCADE's mesher refined one face for over 30 minutes; the time ceiling could not fire)."""
import json
import os
import queue
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.plugins.mesh2step import splitrun as sr  # noqa: E402


class _Proc:
    returncode = 0

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        return 0


class Fake:
    """Stands in for a piece's worker: the first run of each piece reports a step that has run for hours and never
    ends; a run in faceted mode finishes."""
    launches = []

    def __init__(self, k, n, spec, env, log):
        self.k, self.spec = k, spec
        self.proc, self.q = _Proc(), queue.Queue()
        self.frac, self.done, self.error, self.summary, self.started = 0.0, False, "", "", 0.0
        job = json.load(open(spec))
        Fake.launches.append(job["params"].get("mode"))
        if job["params"].get("mode") == "faceted":
            open(job["out"], "w").write("STEP")
            self.q.put("@@" + json.dumps({"s": "faceted"}))
            self.q.put(None)
        else:
            self.q.put("@@" + json.dumps({"l": "  … still checking the solid (writing and re-reading the STEP) (59:59 in this step, 1:02:00 in all)"}))


class HardStep(unittest.TestCase):
    def test_parser(self):
        self.assertEqual(sr.stuck_step("  … still measuring the result against the mesh (7:32 in this step, 9:00 in all)"),
                         ("measuring the result against the mesh", 452))
        self.assertIsNone(sr.stuck_step("[piece 1/2] Faces in STEP: 1168"))
        self.assertLess(sr._step_limit("checking the solid"), sr._step_limit("fitting surface patches"))

    def test_a_stuck_piece_is_stopped_and_done_again_faceted(self):
        d = tempfile.mkdtemp()
        stl, step = os.path.join(d, "p1.stl"), os.path.join(d, "p1.step")
        open(stl, "w").write("x")
        keep = sr._Child
        sr._Child = Fake
        Fake.launches = []
        lines = []
        try:
            sums = sr._run_pieces([(stl, step)], {"mode": "surface"}, 1.0, 1, lines.append, lambda f: None, dict(os.environ), 0, 1)
        finally:
            sr._Child = keep
        self.assertEqual(Fake.launches, ["surface", "faceted"])
        self.assertTrue(os.path.exists(step))
        self.assertTrue(any("exact faceted solid" in x for x in lines))
        self.assertEqual(sums, ["faceted"])


if __name__ == "__main__":
    unittest.main()


class HealSlivers(unittest.TestCase):
    def test_a_valid_solid_is_left_alone(self):
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from tostep.plugins.mesh2step import classic as c
        self.assertIsNone(c._heal_tiny_invalid(BRepPrimAPI_MakeBox(10, 10, 10).Shape(), 0.08))
        self.assertIsNone(c._heal_tiny_invalid(None, 0.08))
