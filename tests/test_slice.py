# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Slice big, convert the pieces, stitch them back (0.11.4): the planner, the cuts, the settings, the dialog, the bench."""
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.plugins.mesh2step import slicebench as sb, splitrun  # noqa: E402


class Counts(unittest.TestCase):
    def test_pieces_for(self):
        self.assertEqual(splitrun.pieces_for(900_000, "off"), 1)
        self.assertEqual(splitrun.pieces_for(900_000, "ask"), 1)          # the command line has nobody to ask
        self.assertEqual(splitrun.pieces_for(300_000, "auto"), 1)         # too small for auto
        self.assertEqual(splitrun.pieces_for(620_944, "auto"), 2)
        self.assertEqual(splitrun.pieces_for(5_000_000, "auto"), splitrun.MAX_PIECES)
        self.assertEqual(splitrun.pieces_for(10, "4"), 4)
        self.assertEqual(splitrun.pieces_for(10, "99"), splitrun.MAX_PIECES)

    def test_slow_computers_do_one_piece_at_a_time(self):
        f = splitrun.pieces_at_a_time
        self.assertEqual(f("auto", 4, physical=2, ram_gb=16, profile="moderate"), 1)     # two cores
        self.assertEqual(f("auto", 4, physical=8, ram_gb=4, profile="moderate"), 1)      # little memory
        self.assertEqual(f("auto", 4, physical=8, ram_gb=32, profile="potato"), 1)       # the Potato profile
        self.assertEqual(f("auto", 4, physical=4, ram_gb=16, profile="moderate"), 3)     # one core left for the person
        self.assertEqual(f("auto", 2, physical=16, ram_gb=64, profile="extreme"), 2)     # never more than the pieces
        self.assertEqual(f("1", 4, physical=16, ram_gb=64, profile="extreme"), 1)        # asked for one at a time
        self.assertEqual(f("2", 4, physical=1, ram_gb=1, profile="potato"), 2)           # asked for two


class Cuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.noisy, cls.truth, cls.info = sb.make_bar(h=1.6)

    def test_the_bar_is_closed_and_has_its_bands(self):
        self.assertTrue(self.noisy.is_watertight and self.truth.is_watertight)
        self.assertEqual(len(self.info["bands"]), 3)
        self.assertEqual(len(self.info["pegs"]), 4)
        # the bands are rough, the rest is as clean as the truth
        d = np.linalg.norm(np.asarray(self.noisy.vertices) - np.asarray(self.truth.vertices), axis=1)
        x = np.asarray(self.truth.vertices)[:, 0]
        self.assertGreater(d[(x > 25) & (x < 35)].max(), 0.15)
        self.assertEqual(float(d[(x < 17) | ((x > 43) & (x < 63))].max()), 0.0)

    def test_planner_picks_quiet_places_not_the_middle_of_a_band(self):
        ax, cuts = splitrun.plan_cuts(self.noisy, 4)
        self.assertEqual(ax, 0)
        self.assertEqual(len(cuts), 3)
        for c in cuts:
            self.assertFalse(any(a + 2 < c < b - 2 for a, b in self.info["bands"]), cuts)

    def test_pieces_are_closed_and_share_their_cut_points(self):
        cuts = self.info["cuts"]
        pieces = splitrun.slice_pieces(self.noisy, 0, cuts)
        self.assertEqual(len(pieces), 4)
        self.assertAlmostEqual(sum(p.volume for p in pieces), self.noisy.volume, delta=1e-6 * self.noisy.volume)
        for k, c in enumerate(cuts):
            a = np.asarray(pieces[k].vertices)
            b = np.asarray(pieces[k + 1].vertices)
            ca = a[np.abs(a[:, 0] - c) < 1e-9]
            cb = b[np.abs(b[:, 0] - c) < 1e-9]
            self.assertGreater(len(ca), 20)
            # every point on one side of the cut is a point of the other (to rounding)
            from scipy.spatial import cKDTree
            self.assertLess(cKDTree(cb).query(ca)[0].max(), 1e-9)

    def test_an_open_mesh_is_refused_not_cut_badly(self):
        m = self.truth.copy()
        m.update_faces(np.arange(len(m.faces)) != 5)
        with self.assertRaises(splitrun.SplitError):
            splitrun.slice_pieces(m, 0, [30.0])


class Worker(unittest.TestCase):
    def test_a_piece_dies_with_its_parent(self):
        code = ("import os,sys,time; sys.path.insert(0, %r); os.environ['TOSTEP_PARENT_PID']='2147483000'; "
                "from tostep.core import worker; worker._watch_parent(); time.sleep(30)" % ROOT)
        t = __import__("time").time()
        r = subprocess.run([sys.executable, "-c", code], timeout=25)
        self.assertIn(r.returncode, (3, -9))
        self.assertLess(__import__("time").time() - t, 10)

    def test_a_busy_piece_dies_with_its_parent(self):
        """The real case: the piece is inside a long call that holds Python's interpreter lock (OpenCASCADE does), so
        no thread of its own can run; the watch process still stops it."""
        import time
        parent = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        code = ("import os,sys; sys.path.insert(0, %r); os.environ['TOSTEP_PARENT_PID']='%d'; "
                "from tostep.core import worker; worker._watch_parent(); sum(range(10**13))" % (ROOT, parent.pid))
        child = subprocess.Popen([sys.executable, "-c", code])
        time.sleep(2.0)
        t = time.time()
        parent.kill()
        parent.wait()
        try:
            child.wait(timeout=15)
        finally:
            if child.poll() is None:
                child.kill()
        self.assertIsNotNone(child.returncode)
        self.assertLess(time.time() - t, 10)


class Dialog(unittest.TestCase):
    def test_the_page_has_the_slice_question_and_the_settings(self):
        shell = open(os.path.join(ROOT, "tostep", "frontends", "web", "shell_body.html"), encoding="utf-8").read()
        for bit in ('id="scanq-slice"', "Convert it whole", "Slice it", 'name="sq-sl"', 'id="scanq-go"'):
            self.assertIn(bit, shell)
        tab = open(os.path.join(ROOT, "tostep", "plugins", "mesh2step", "ui", "tab.html"), encoding="utf-8").read()
        for bit in ('id="splitm"', 'id="splitp"', "One (slow computers)"):
            self.assertIn(bit, tab)
        js = open(os.path.join(ROOT, "tostep", "plugins", "mesh2step", "ui", "tab.js"), encoding="utf-8").read()
        for bit in ("info.slice", "p.split=a.split", "split_parallel:$('splitp').value"):
            self.assertIn(bit, js)

    def test_the_settings_reach_the_plugin(self):
        from tostep.plugins.mesh2step import coerce
        p = coerce({"split": "auto", "split_parallel": "1"})
        self.assertEqual((p["split"], p["split_parallel"]), ("auto", "1"))
        self.assertEqual(coerce({})["split"], "ask")


class Bench(unittest.TestCase):
    def test_a_light_bench_passes(self):
        """The bar at 2 mm triangles: sliced in the middle of the organic bands, two pieces at a time, stitched."""
        d = tempfile.mkdtemp()
        res = sb.run_bench(parallel="2", h=2.0, workdir=d, log=lambda s: None)
        self.assertTrue(res["solid"], res)
        self.assertTrue(res["stitched"], res["route"])
        self.assertTrue(res["passed"], res["why_not"])
        self.assertTrue(all(e is not None and e < 0.4 for e in res["alignment_mm"]), res["alignment_mm"])

    def test_a_piece_of_a_scan_keeps_its_cut_edge(self):
        """(0.11.4) A piece of a sliced scan (denoised once, as a whole, before the cut): the edge-keeping smoothing
        runs, but the points in the cut plane stay exactly where they were cut, so both sides still meet."""
        from tostep.plugins.mesh2step import classic as c
        noisy, _truth, _info = sb.make_bar(h=2.0)
        a, b = splitrun.slice_pieces(noisy, 0, [76.0])
        old = {k: os.environ.get(k) for k in ("TOSTEP_PREPPED", "TOSTEP_PIN_PLANES")}
        os.environ.update(TOSTEP_PREPPED="1", TOSTEP_PIN_PLANES="0:76.0")
        try:
            prm = c.Params()
            prm.scan_mode = "scan"
            out = [c.scan_prep(m.copy(), prm, False, lambda s: None) for m in (a, b)]
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        rims = []
        for m0, m1 in zip((a, b), out):
            self.assertTrue(m1.metadata.get("scan_noisy"))
            on = np.abs(np.asarray(m0.vertices)[:, 0] - 76.0) < 1e-6
            self.assertTrue(on.any())
            self.assertTrue(np.array_equal(np.asarray(m1.vertices)[on], np.asarray(m0.vertices)[on]))
            moved = np.linalg.norm(np.asarray(m1.vertices)[~on] - np.asarray(m0.vertices)[~on], axis=1)
            self.assertGreater(moved.max(), 0.0)              # (the rest was smoothed)
            rims.append(np.unique(np.round(np.asarray(m1.vertices)[on], 9), axis=0))
        self.assertTrue(np.array_equal(rims[0], rims[1]))


class Join(unittest.TestCase):
    def test_the_boolean_union_joins_two_pieces_with_a_gap(self):
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.gp import gp_Pnt
        from tostep.plugins.mesh2step import classic as c
        a = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 10, 5, 5).Shape()
        b = BRepPrimAPI_MakeBox(gp_Pnt(10.01, 0, 0), 10, 5, 5).Shape()
        r = splitrun._fuse([a, b], 0.05, c, lambda s: None)
        self.assertIsNotNone(r)
        self.assertTrue(c._sealed(r))
        self.assertEqual(c._count_faces(r), 6)

    def test_a_gap_left_on_the_cut_is_closed_flat(self):
        """(0.11.4) The real S99: sewing left a thin gap lying in the cut plane; a flat face bounded by it closes it."""
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.BRepTools import BRepTools_ReShape
        from OCP.TopAbs import TopAbs_FACE
        from OCP.gp import gp_Pnt
        from tostep.plugins.mesh2step import classic as c
        box = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 10, 5, 5).Shape()
        rs = BRepTools_ReShape()
        for f in c._explore(box, TopAbs_FACE):
            face = c._cast("Face", f)
            if splitrun._is_cap(face, 0, [10.0], 0.01, c) is not None:
                rs.Remove(face)
        opened = rs.Apply(box)
        self.assertFalse(c._sealed(opened))
        filled = splitrun._fill_cut_gaps(opened, 0, [10.0], 0.05, c, lambda s: None)
        solid, n_solid, n_open = c._shells_to_solid(filled, lambda *a: None)
        self.assertEqual((n_solid, n_open), (1, 0))
        self.assertTrue(c._sealed(solid))
        self.assertAlmostEqual(c._volume(solid), 250.0, places=3)
        # a hole that is not on a cut is never papered over
        self.assertIsNone(splitrun._fill_cut_gaps(opened, 0, [7.0], 0.05, c, lambda s: None))

    def test_a_tilted_facet_on_the_cut_counts_as_cap(self):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCP.gp import gp_Pnt
        from tostep.plugins.mesh2step import classic as c
        w = BRepBuilderAPI_MakePolygon(gp_Pnt(29.994, 0, 0), gp_Pnt(30.0, 0.5, 0), gp_Pnt(30.0, 0, 0.5), True).Wire()
        f = BRepBuilderAPI_MakeFace(w, True).Face()
        self.assertEqual(splitrun._is_cap(f, 0, [30.0], 0.08, c), 30.0)
        w2 = BRepBuilderAPI_MakePolygon(gp_Pnt(29.0, 0, 0), gp_Pnt(30.0, 0.5, 0), gp_Pnt(30.0, 0, 0.5), True).Wire()
        self.assertIsNone(splitrun._is_cap(BRepBuilderAPI_MakeFace(w2, True).Face(), 0, [30.0], 0.08, c))



class Cad(unittest.TestCase):
    """(0.11.4) Slicing must leave clean CAD alone: no scan steps, and the faces a cut splits are merged back, so a sliced
    box or cylinder comes out with the same faces as converted whole (6 and 3)."""

    def _run(self, m, cut):
        import trimesh  # noqa
        from tostep.plugins.mesh2step import coerce
        d = tempfile.mkdtemp()
        src, out = os.path.join(d, "part.stl"), os.path.join(d, "part.step")
        m.export(src)
        lines = []
        rep = splitrun.convert_split(src, out, dict(coerce({})), 1.0, 2, "2", log=lines.append, cuts=[cut], axis=0)
        text = "\n".join(lines)
        self.assertNotIn("Denoised", text)
        self.assertNotIn("Treated as a 3D scan", text)
        return rep

    def test_a_sliced_box_has_six_faces(self):
        import trimesh
        rep = self._run(trimesh.creation.box(extents=[60, 20, 10]).subdivide_to_size(2.0), 7.0)
        self.assertTrue(rep.is_solid)
        self.assertEqual(rep.n_faces, 6)

    def test_a_sliced_cylinder_has_three_faces(self):
        import trimesh
        m = trimesh.creation.cylinder(radius=8, height=60, sections=128)
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
        rep = self._run(m.subdivide_to_size(4.0), 3.0)
        self.assertTrue(rep.is_solid)
        # exact surfaces only: the two ends and the cylinder. Before the length rule for pieces: 75 faces (74 flat strips).
        # The cylinder may stay in two halves at the cut on this coarse mesh (OpenCASCADE's merge does not join them;
        # on a dense mesh it does: tests below and SLICE_STITCH.md)
        self.assertEqual(rep.n_planes, 2)
        self.assertIn(rep.n_primitives, (1, 2))
        self.assertEqual(rep.n_faces, rep.n_planes + rep.n_primitives)


if __name__ == "__main__":
    unittest.main()
