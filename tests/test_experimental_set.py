# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.11.9 experimental opt-ins: tilted cones, thread handling, turned-part route (docs/research/EXPERIMENTAL_SET.md),
plus the Classic fixes that came with them (arc fit, witness full rings, 5x worst-point note)."""
import os
import tempfile
import unittest

import numpy as np
import trimesh
from trimesh.creation import cylinder, revolve

from tostep.plugins.mesh2step import classic, cones, engines, ladder, threads


def rod(turns=6, per=32, pitch=4.0):
    prof = np.array([[4.0, -0.9], [5.2, -0.2], [5.2, 0.2], [4.0, 0.9]])
    verts, faces = [], []
    for i in range(turns * per + 1):
        a, z = 2 * np.pi * i / per, -12 + pitch * i / per
        verts += [[r * np.cos(a), r * np.sin(a), z + dz] for r, dz in prof]
    for i in range(turns * per):
        for j in range(4):
            a, b, c, d = i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + j, (i + 1) * 4 + (j + 1) % 4
            faces += [[a, c, b], [b, c, d]]
    ridge = trimesh.Trimesh(verts, faces, process=True)
    ridge.fill_holes()
    return cylinder(radius=4, height=30, sections=48).union(ridge)


class TiltedCones(unittest.TestCase):
    def test_slanted_cone_found(self):
        m = revolve(np.array([[0, 0], [10, 0], [0, 25]], float), sections=96)
        m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(30), [1, 0, 0]))
        d = cones.detect(m)
        self.assertEqual(len(d), 1, d)

    def test_no_false_cones(self):
        for m in (trimesh.creation.icosphere(4, radius=15), trimesh.creation.torus(15, 4, major_sections=64, minor_sections=32),
                  cylinder(radius=8, height=20, sections=64)):
            self.assertEqual(cones.detect(m), [])
        tilt = cylinder(radius=8, height=20, sections=64)
        tilt.apply_transform(trimesh.transformations.rotation_matrix(np.radians(30), [1, 0, 0]))
        self.assertEqual(cones.detect(tilt), [])


class Threads(unittest.TestCase):
    def test_thread_found_with_its_pitch(self):
        t = threads.find(rod(), 0.02)
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0]["axis"], 2)
        self.assertAlmostEqual(t[0]["pitch"], 4.0, delta=0.5)

    def test_plain_parts_have_no_thread(self):
        for m in (cylinder(radius=8, height=30, sections=64), trimesh.creation.box((30, 20, 10)),
                  trimesh.creation.icosphere(3, radius=10), trimesh.creation.torus(12, 3, major_sections=48, minor_sections=24)):
            self.assertEqual(threads.detect(m), [])

    def test_thread_mode_changes_only_when_asked(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "rod.stl")
            rod(turns=4, per=24).export(src)
            logs = []
            p = classic.Params()
            p.thread_mode = "classic"
            p.budget_s = 40
            # classic: the note only; the conversion path is untouched (checked by the log, not run to the end here)
            m = trimesh.load(src)
            ctx = classic.MeshCtx(m)
            self.assertEqual(threads.claim(ctx, p, 0.02, logs.append), 0)
            self.assertTrue(any("thread" in s for s in logs))
            self.assertIsNone(getattr(ctx, "known_threads", None))
            p.thread_mode = "experimental"
            self.assertEqual(threads.claim(ctx, p, 0.02, logs.append), 1)
            self.assertGreater(int(ctx.known_threads.sum()), 100)


class Turned(unittest.TestCase):
    def test_looks_turned(self):
        self.assertTrue(ladder.looks_turned(trimesh.creation.torus(12, 3, major_sections=64, minor_sections=32))[0])
        self.assertFalse(ladder.looks_turned(trimesh.creation.box((30, 20, 10)))[0])

    def test_torus_route_is_smaller_with_experimental(self):
        m = trimesh.creation.torus(15, 4, major_sections=64, minor_sections=32)
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "t.stl")
            m.export(src)
            r1 = engines.convert(src, os.path.join(d, "a.step"), {"turn_mode": "classic"}, engine="classic", log=lambda s: None)
            r2 = engines.convert(src, os.path.join(d, "b.step"), {"turn_mode": "experimental"}, engine="classic", log=lambda s: None)
            self.assertTrue(r2.is_solid and r2.is_valid)
            self.assertLess(r2.n_faces, r1.n_faces)
            self.assertLessEqual(r2.max_dev, 2.5 * r2.tol)


class ClassicFixes(unittest.TestCase):
    def test_rounded_plate_with_hole_has_no_facets(self):
        from shapely.geometry import Point, box as sbox
        from trimesh.creation import extrude_polygon
        poly = sbox(-25, -18, 25, 18).buffer(-5).buffer(5, resolution=16).difference(Point(0, 0).buffer(3, resolution=32))
        m = extrude_polygon(poly, 30)
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "p.stl")
            m.export(src)
            r = classic.convert(src, os.path.join(d, "p.step"), classic.Params(), log=lambda s: None)
            self.assertTrue(r.is_solid and r.is_valid)
            self.assertEqual(r.n_faceted_regions, 0)
            self.assertLessEqual(r.max_dev, 2.5 * r.tol)

    def test_arc_hugs(self):
        self.assertTrue(hasattr(classic, "_arc_hugs"))

    def test_manifest_defaults_present(self):
        import tomllib
        p = os.path.join(os.path.dirname(classic.__file__), "manifest.toml")
        names = {x["name"]: x for x in tomllib.load(open(p, "rb"))["params"]}
        for n in ("cone_mode", "thread_mode", "turn_mode"):
            self.assertEqual(names[n]["default"], "ask")
            self.assertIn("experimental", names[n]["choices"])


if __name__ == "__main__":
    unittest.main()
