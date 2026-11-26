# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) A stopped or failed job: its half-made working files go, its log stays, Files/ is never touched."""
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.frontends.web.server import App  # noqa: E402


class Purge(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.work, self.out = os.path.join(self.d, "work"), os.path.join(self.d, "Files")
        os.makedirs(self.out)
        os.makedirs(os.path.join(self.out, "S99"))
        open(os.path.join(self.out, "S99", "S99.log.txt"), "w").write("log")
        self.app = App(self.work, self.out)

    def test_cancelled_job_loses_partial_files_but_keeps_log(self):
        tmp = os.path.join(self.work, "j1.step"); open(tmp, "w").write("half")
        pieces = os.path.join(self.work, "j1_pieces"); os.makedirs(pieces); open(os.path.join(pieces, "piece1.stl"), "w").write("x")
        job = {"id": "j1", "state": "cancelled", "pieces_tmp": pieces, "status_file": None, "labelled_tmp": None}
        lines = []
        self.app._purge_partial(job, tmp, lines.append)
        self.assertFalse(os.path.exists(tmp))
        self.assertFalse(os.path.exists(pieces))
        self.assertTrue(os.path.exists(os.path.join(self.out, "S99", "S99.log.txt")))
        self.assertTrue(any("log is kept" in x for x in lines))

    def test_old_leftovers_are_swept_at_start_but_fresh_ones_stay(self):
        old, new = os.path.join(self.work, "old.step"), os.path.join(self.work, "new.step")
        open(old, "w").write("x"); open(new, "w").write("x")
        t = time.time() - 5 * 3600
        os.utime(old, (t, t))
        self.app._sweep_stale()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(new))
        self.assertTrue(os.path.exists(os.path.join(self.out, "S99", "S99.log.txt")))


if __name__ == "__main__":
    unittest.main()
