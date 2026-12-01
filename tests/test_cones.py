# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""EXPERIMENTAL cone recognition (0.11.8, cones.py; docs/research/CONE_RECOGNITION.md)."""
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

import numpy as np
import trimesh
from trimesh.creation import revolve

from tostep.plugins.mesh2step import classic, cones


def rv(pts, n=96):
    return revolve(np.array(pts, float), sections=n)


FRUSTUM = [[0, 0], [10, 0], [5, 25], [0, 25]]
CHAMFERED = [[0, 0], [9, 0], [10, 1], [10, 19], [9, 20], [0, 20]]


class Detect(unittest.TestCase):
    def test_cones_are_found(self):
        self.assertEqual(len(cones.detect(rv(FRUSTUM))), 1)
        self.assertEqual(len(cones.detect(rv(CHAMFERED))), 2)                 # top and bottom chamfer
        self.assertIn("90°", cones.detect(rv(CHAMFERED))[0])                  # included angle, as CAD gives it
        self.assertEqual(len(cones.detect(rv([[0, 0], [10, 0], [0, 25]]))), 1)  # runs to its tip

    def test_other_shapes_are_not_cones(self):
        for m in (trimesh.creation.cylinder(10, 30, sections=96), trimesh.creation.icosphere(4, radius=15),
                  trimesh.creation.torus(15, 4, major_sections=96, minor_sections=48), trimesh.creation.box((40, 30, 20))):
            self.assertEqual(cones.detect(m), [], m)

    def test_any_axis(self):
        m = rv(FRUSTUM)
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        self.assertEqual(len(cones.detect(m)), 1)

    def test_a_partial_band_is_left_to_classic(self):
        # half a frustum (a cut along its axis): Classic fits it already; only full rings are claimed
        m = rv(FRUSTUM)
        half = m.slice_plane([0, 0, 0], [1, 0, 0], cap=True)
        self.assertEqual(cones.detect(half), [])

    def test_off_unless_asked(self):
        ctx = classic.MeshCtx(rv(FRUSTUM))
        self.assertEqual(cones.claim(ctx, classic.Params(), 0.02, lambda s: None), 0)
        self.assertEqual(cones.claim(ctx, classic.Params(cone_mode="ask"), 0.02, lambda s: None), 0)
        self.assertEqual(cones.claim(ctx, classic.Params(cone_mode="experimental"), 0.02, lambda s: None), 1)


class Convert(unittest.TestCase):
    def run_one(self, mesh, mode):
        d = tempfile.mkdtemp()
        try:
            src, dst = os.path.join(d, "p.stl"), os.path.join(d, "p.step")
            mesh.export(src)
            return classic.convert(src, dst, classic.Params(cone_mode=mode), log=lambda s: None)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_frustum_becomes_three_faces(self):
        before, after = self.run_one(rv(FRUSTUM), "classic"), self.run_one(rv(FRUSTUM), "experimental")
        self.assertGreater(before.n_faces, 90)                                 # 96 flat triangles as before
        self.assertTrue(after.is_solid)
        self.assertEqual(after.n_faces, 3)
        self.assertLessEqual(after.max_dev, after.tol)

    def test_cone_volume_check_passes(self):
        r = self.run_one(rv([[0, 0], [10, 0], [0, 25]]), "experimental")
        self.assertTrue(r.is_solid)
        self.assertFalse(r.volume_note)                                        # classic: 1.93 % light, flagged
        self.assertLess(r.max_dev, 2 * r.tol)


class PageQuestion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tostep.frontends.web import server as webui
        cls.tmp = tempfile.mkdtemp()
        cls.app = webui.App(os.path.join(cls.tmp, "work"), os.path.join(cls.tmp, "out"))
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), webui.make_handler(cls.app, webui.build_page(cls.app.reg)))
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close(); shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, path, body=None, raw=None):
        req = urllib.request.Request(self.url + path, data=raw if raw is not None else json.dumps(body).encode(),
                                     headers={"X-Token": self.app.token, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read() or b"{}")

    def upload(self, mesh, name):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, name); mesh.export(p)
            with open(p, "rb") as f:
                return self.call("/api/upload?name=" + name, raw=f.read())["id"]

    def test_cones_reported_only_when_asked(self):
        fid = self.upload(rv(CHAMFERED), "chamfered.stl")
        self.assertEqual(len(self.call("/api/scancheck", {"file": fid, "cones": True})["cones"]), 2)
        self.assertNotIn("cones", self.call("/api/scancheck", {"file": fid}))
        self.assertEqual(self.call("/api/scancheck", {"file": self.upload(trimesh.creation.box((9, 9, 9)), "b.stl"),
                                                      "cones": True})["cones"], [])

    def test_dialog_and_setting_are_on_the_page(self):
        page = urllib.request.urlopen(self.url + "/?t=" + self.app.token, timeout=30).read().decode()
        for bit in ('id="scanq-cone"', 'name="sq-cn"', 'id="conem"', "cone_mode", "EXPERIMENTAL cone recognition"):
            self.assertIn(bit, page)


if __name__ == "__main__":
    unittest.main()
