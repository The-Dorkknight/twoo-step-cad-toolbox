# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) A face OpenCASCADE's mesher refined without end (S99, 24 November 2026): a 15 mm^2 lathe face trimmed by
172 short edges. Meshing it at the check's fineness ran for over 30 minutes on one core and left the author's sliced
S99 job stuck at 88 %. classic.mesh_shape (smallest element twice the deflection) meshes it in well under a second, and the face then shows up as one the check must repair.
The meshing runs in a child process so a regression shows as a timeout, not a hung test run."""
import gzip
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _mesh(path, q):
    from tostep.plugins.mesh2step import classic as c
    s = c.read_step(path)
    c.mesh_shape(s, 0.0816 * 0.2, 0.5)
    tm = c.shape_to_mesh(s, 0.0816 * 0.2)
    q.put(float(tm.area) if tm is not None else 0.0)


class RunawayMesh(unittest.TestCase):
    def test_the_s99_face_meshes_quickly(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "face.step")
        with gzip.open(os.path.join(ROOT, "tests", "data", "runaway_face.step.gz"), "rb") as a, open(path, "wb") as b:
            shutil.copyfileobj(a, b)
        ctx = mp.get_context("spawn")
        q = ctx.Queue()
        p = ctx.Process(target=_mesh, args=(path, q))
        p.start()
        p.join(60)
        if p.is_alive():
            p.kill()
            self.fail("meshing the S99 face did not finish in 60 s (the mesher is refining without end again)")
        # it is drawn (about 20.7 mm^2 against its true 15.3: the trimming edges are off its surface), so the
        # drawn-faces check now sees it as a bad face to repair instead of never finishing
        a = q.get(timeout=5)
        self.assertGreater(a, 0.0)
        self.assertGreater(abs(a - 15.32), 0.03 * 15.32)


if __name__ == "__main__":
    unittest.main()
