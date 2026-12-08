# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.12.4) Choose bodies before converting, for every tool: tostep.core.bodies and the server's generic hook."""
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np
import trimesh

from tostep.core import bodies
from tests import test_tabs as _tt


def three_boxes(path):
    parts = []
    for i, (sx, sy, sz) in enumerate([(10, 10, 5), (6, 6, 6), (4, 4, 12)]):
        b = trimesh.creation.box(extents=(sx, sy, sz))
        b.apply_translation((i * 30 + sx / 2, sy / 2, sz / 2))
        parts.append(b)
    m = trimesh.util.concatenate(parts)
    m.export(path)
    return path


def three_solids_step(path):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.STEPControl import STEPControl_Writer, STEPControl_StepModelType
    comp, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(comp)
    for i, (sx, sy, sz) in enumerate([(10, 10, 5), (6, 6, 6), (4, 4, 12)]):
        from OCP.gp import gp_Pnt
        b.Add(comp, BRepPrimAPI_MakeBox(gp_Pnt(i * 30, 0, 0), sx, sy, sz).Shape())
    w = STEPControl_Writer()
    w.Transfer(comp, STEPControl_StepModelType.STEPControl_AsIs)
    w.Write(path)
    return path


class Core(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_mesh_lists_three_in_a_stable_order(self):
        p = three_boxes(os.path.join(self.tmp, "m.stl"))
        r = bodies.list_bodies(p)
        self.assertEqual(r["count"], 3)
        self.assertEqual([b["n"] for b in r["bodies"]], [1, 2, 3])
        self.assertEqual([round(b["origin"][0]) for b in r["bodies"]], [0, 30, 60])        # left to right
        self.assertAlmostEqual(r["bodies"][0]["volume"], 500.0, places=1)
        self.assertTrue(all(b["tris"] for b in r["bodies"]))

    def test_mesh_filter_leaves_out_the_unticked(self):
        p = three_boxes(os.path.join(self.tmp, "m.stl"))
        out, total, kept = bodies.filter_file(p, [2], os.path.join(self.tmp, "o"), expect_count=3)
        self.assertEqual((total, kept), (3, 2))
        r = bodies.list_bodies(out)
        self.assertEqual(r["count"], 2)
        self.assertEqual([round(b["size"][2]) for b in r["bodies"]], [5, 12])

    def test_everything_unticked_is_refused(self):
        p = three_boxes(os.path.join(self.tmp, "m.stl"))
        with self.assertRaises(bodies.BodiesError):
            bodies.filter_file(p, [1, 2, 3], os.path.join(self.tmp, "o"))

    def test_stale_list_is_refused(self):
        p = three_boxes(os.path.join(self.tmp, "m.stl"))
        with self.assertRaises(bodies.BodiesError):
            bodies.filter_file(p, [1], os.path.join(self.tmp, "o"), expect_count=5)

    def test_step_lists_and_filters_solids(self):
        p = three_solids_step(os.path.join(self.tmp, "s.step"))
        r = bodies.list_bodies(p)
        self.assertEqual(r["count"], 3)
        self.assertAlmostEqual(r["bodies"][1]["volume"], 216.0, places=1)
        out, total, kept = bodies.filter_file(p, [1, 3], os.path.join(self.tmp, "o"))
        self.assertEqual((total, kept), (3, 1))
        r2 = bodies.list_bodies(out)
        self.assertEqual(r2["count"], 1)
        self.assertAlmostEqual(r2["bodies"][0]["volume"], 216.0, places=1)

    def test_touching_parts_are_one_body(self):
        a = trimesh.creation.box(extents=(10, 10, 10))
        b = trimesh.creation.box(extents=(10, 10, 10))
        b.apply_translation((10, 0, 0))                 # shares a face with a
        p = os.path.join(self.tmp, "t.stl")
        trimesh.util.concatenate([a, b]).export(p)
        self.assertEqual(bodies.list_bodies(p)["count"], 1)

    def test_unknown_type_gets_a_sentence(self):
        with self.assertRaises(bodies.BodiesError):
            bodies.list_bodies(os.path.join(self.tmp, "x.docx"))


class Hook(_tt.Server):
    def _list(self, fid):
        self.call("/api/bodies/start", {"file": fid})
        for _ in range(300):
            code, st = self.call("/api/bodies/state", {})
            if st.get("done"):
                return st
            time.sleep(0.1)

    def test_mesh_tab_lists_then_converts_without_the_unticked_body(self):
        p = three_boxes(os.path.join(self.tmp, "boxes.stl"))
        with open(p, "rb") as f:
            code, up = self.call("/api/upload?name=boxes.stl", raw=f.read())
        st = self._list(up["id"])
        self.assertEqual(st.get("error", ""), "")
        self.assertEqual(st["count"], 3)
        code, r = self.call("/api/run", {"kind": "convert", "file": up["id"],
                                         "params": {"mode": "faceted", "exclude": [2], "exclude_of": 3}})
        j = self.wait(r["job"])
        self.assertEqual(j["state"], "done", j.get("error"))
        self.assertIn("Kept 2 of 3 bodies", "\n".join(self.app.jobs[r["job"]]["log"]))
        out = bodies.list_bodies(j["saved_to"])
        self.assertEqual(out["count"], 2)

    def test_cad_tab_converts_without_the_unticked_solid(self):
        p = three_solids_step(os.path.join(self.tmp, "parts.step"))
        with open(p, "rb") as f:
            code, up = self.call("/api/upload?name=parts.step", raw=f.read())
        st = self._list(up["id"])
        self.assertEqual(st["count"], 3)
        code, r = self.call("/api/run", {"kind": "cad", "file": up["id"],
                                         "params": {"exclude": [1, 2], "exclude_of": 3}})
        j = self.wait(r["job"])
        self.assertEqual(j["state"], "done", j.get("error"))
        self.assertEqual(bodies.list_bodies(j["saved_to"])["count"], 1)

    def test_stale_list_stops_the_job_with_a_sentence(self):
        p = three_boxes(os.path.join(self.tmp, "b2.stl"))
        with open(p, "rb") as f:
            code, up = self.call("/api/upload?name=b2.stl", raw=f.read())
        code, r = self.call("/api/run", {"kind": "convert", "file": up["id"],
                                         "params": {"mode": "faceted", "exclude": [1], "exclude_of": 7}})
        j = self.wait(r["job"])
        self.assertEqual(j["state"], "error")
        self.assertIn("out of date", j["error"])


for _n in dir(_tt.Server):                       # run only this class's own tests, not the ones it inherits
    if _n.startswith("test_") and _n not in Hook.__dict__:
        setattr(Hook, _n, None)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- (0.12.5) the bug report: plug-ins without a tab
import textwrap
from tests.test_contract import write_plugin
from tostep.core import registry


def _with_plugins(extra_root):
    old = os.environ.get("TOSTEP_PLUGIN_PATH")
    os.environ["TOSTEP_PLUGIN_PATH"] = extra_root
    try:
        return registry.discover(fresh=True)
    finally:
        if old is None:
            os.environ.pop("TOSTEP_PLUGIN_PATH", None)
        else:
            os.environ["TOSTEP_PLUGIN_PATH"] = old
        registry._cache = None


SIB = textwrap.dedent('''
    contract = 1
    id = "{id}"
    name = "Sibling {id}"
    version = "0.1.0"
    status = "stable"
    summary = "A helper with a kind but no tab."
    kind = "{kind}"
    requires = ["jetwash"]
    entry = "{id}:run"
    [io]
    inputs = [".gcode"]
    output = "{{stem}}.stl"
    preview = false
    mesh_preview = false
    {extra}
''')


class NoTabPlugins(unittest.TestCase):
    def build(self, extra):
        from tostep.frontends.web import server
        d = tempfile.mkdtemp()
        write_plugin(d, "sibone", SIB.format(id="sibone", kind="sibk", extra=extra))
        reg = _with_plugins(d)
        self.assertEqual(reg.errors, [], reg.errors)
        self.assertEqual(reg.plugins["sibone"].problem, "")
        return reg, server.build_page(reg).decode()

    def test_a_tabless_plugin_gets_the_kind_lists_through_what_it_requires(self):
        reg, html = self.build("")
        import re
        kt = json_after(html, "KIND_TAB")
        self.assertEqual(kt.get("sibk"), "wash")                       # jetwash's tab (it requires jetwash)
        self.assertIn("sibk", json_after(html, "NO_PREVIEW"))           # so the viewer is not opened on an .stl
        self.assertIn("sibk", json_after(html, "NO_ORIG"))

    def test_web_joins_names_the_tab(self):
        reg, html = self.build('[web]\njoins = "conv"')
        self.assertEqual(json_after(html, "KIND_TAB").get("sibk"), "conv")
        self.assertNotIn('id="t-conv2"', html)

    def test_joins_must_look_like_a_tab_id(self):
        d = tempfile.mkdtemp()
        write_plugin(d, "sibtwo", SIB.format(id="sibtwo", kind="sibt", extra='[web]\njoins = "Not A Tab"'))
        reg = _with_plugins(d)
        self.assertTrue(any("joins" in str(e) for e in reg.errors) or reg.plugins["sibtwo"].problem, reg.errors)

    def test_bodies_needs_both_hooks(self):
        d = tempfile.mkdtemp()
        write_plugin(d, "sibthree", SIB.format(id="sibthree", kind="sibu", extra='[bodies]\nlist = "sibthree:lister"'))
        reg = _with_plugins(d)
        self.assertTrue(any("bodies" in str(e) for e in reg.errors) or reg.plugins["sibthree"].problem, reg.errors)

    def test_bodies_flags_only_where_they_can_work(self):
        reg = registry.discover(fresh=True)
        self.assertTrue(bodies.offered(reg.plugins["mesh2step"]))
        self.assertTrue(bodies.offered(reg.plugins["cad2step"]))
        self.assertFalse(bodies.offered(reg.plugins["scad2step"]))      # [bodies] own = true
        d = tempfile.mkdtemp()
        write_plugin(d, "sibfour", SIB.format(id="sibfour", kind="sibv", extra=""))
        reg2 = _with_plugins(d)
        self.assertFalse(bodies.offered(reg2.plugins["sibfour"]))       # .gcode input: the flags are not offered
        d2 = tempfile.mkdtemp()
        write_plugin(d2, "sibfive", SIB.format(id="sibfive", kind="sibw",
                     extra='[bodies]\nlist = "sibfive:lister"\nfilter = "sibfive:filterer"'),
                     code="def run(job):\n    return job.out\ndef lister(path, preview=True):\n    return {'kind':'plate','count':2,'bodies':[{'n':1,'size':[1,1,1],'origin':[0,0,0],'volume':1,'faces':1},{'n':2,'size':[1,1,1],'origin':[2,0,0],'volume':1,'faces':1}]}\n"
                          "def filterer(path, exclude, out_dir, expect_count=None):\n    return (path, 2, 2 - len(exclude))\n")
        reg3 = _with_plugins(d2)
        pl = reg3.plugins["sibfive"]
        self.assertTrue(bodies.offered(pl))
        self.assertEqual(bodies.list_for(pl, "x.gcode")["count"], 2)    # the plug-in's own lister, not "only mesh and CAD"
        self.assertEqual(bodies.filter_for(pl, "x.gcode", [1], tempfile.mkdtemp()), ("x.gcode", 2, 1))


def json_after(html, name):
    import json
    import re
    m = re.search(r"\b" + name + r"\s*=\s*(\{.*?\}|\[.*?\])\s*[,;]", html)
    if not m:
        raise AssertionError(name + " not found in page")
    return json.loads(m.group(1))


class FitterHonesty(unittest.TestCase):
    """(0.12.5) bug report 5-7: say what the budget covers, don't promise a sewing time that grows faster than quoted,
    and don't call a closed mesh a scan because a few specks were dropped."""
    def test_sewing_estimate_grows_faster_past_20000_faces(self):
        from tostep.core import meshnp
        self.assertAlmostEqual(meshnp.estimate("sew", 20_480), 6.7, places=2)      # the measured figure
        self.assertGreater(meshnp.estimate("sew", 45_785), 60)          # was 29 s

    def test_big_sew_line_does_not_promise_it_has_not_hung(self):
        from tostep.core import meshnp
        out = []
        meshnp.silent(out.append, "Sewing", 45_785, "sew", "faces")
        self.assertTrue(out and "has not hung" not in out[0] and "still working" in out[0], out)
        out2 = []
        meshnp.silent(out2.append, "Sewing", 12_000, "sew", "faces")
        self.assertTrue(not out2 or "has not hung" in out2[0])

    def test_dropping_specks_alone_is_not_scan_evidence(self):
        from tostep.plugins.mesh2step import scanclean
        big = trimesh.creation.icosphere(subdivisions=4, radius=20)
        speck = trimesh.creation.box(extents=(0.1, 0.1, 0.1))
        speck.apply_translation((50, 0, 0))
        m = trimesh.util.concatenate([big, speck])
        out = scanclean.clean(m, "auto", lambda s: None)
        self.assertEqual(out.body_count, 1)
        self.assertFalse(out.metadata.get("scan_cleaned"))
        # a mesh that really had holes still counts as cleaned
        holey = trimesh.creation.icosphere(subdivisions=3, radius=20)
        holey.update_faces(np.arange(len(holey.faces)) > 5)
        self.assertTrue(scanclean.clean(holey, "auto", lambda s: None).metadata.get("scan_cleaned"))


class StrayFaces(unittest.TestCase):
    """(0.12.6) the tape dispenser: a sphere face read back from STEP as the whole sphere minus the patch."""
    def test_a_sphere_face_away_from_the_mesh_is_caught_and_a_matching_one_is_not(self):
        import math
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
        from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
        from tostep.plugins.mesh2step import classic
        r = 10.0
        ico = trimesh.creation.icosphere(subdivisions=4, radius=r)
        cap = ico.copy()
        keep = ico.triangles_center[:, 2] > 0.8 * r
        cap.update_faces(keep)
        cap.remove_unreferenced_vertices()
        ctx = classic.MeshCtx(cap)
        ax = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
        whole = BRepPrimAPI_MakeSphere(ax, r).Shape()                                   # the complement-sized face
        patch = BRepPrimAPI_MakeSphere(ax, r, math.asin(0.8) - 0.01, math.pi / 2).Shape()   # the cap itself
        self.assertGreater(len(classic._stray_faces(whole, ctx, 0.05, 0.05)), 0)
        self.assertEqual(len(classic._stray_faces(patch, ctx, 0.05, 0.05)), 0)
