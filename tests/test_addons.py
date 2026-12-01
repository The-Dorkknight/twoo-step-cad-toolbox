# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.6) Add-on plug-ins (install / update / refuse) and the 3MF reader that needs no lxml.

    python -m pytest tests/test_addons.py -q
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "tests", "data")

from tostep.core import addons, registry, threemf  # noqa: E402

MANIFEST = """contract = 1
id = "{pid}"
name = "Demo {pid}"
version = "{ver}"
status = "experimental"
summary = "A test add-on."
entry = "{pid}:run"
"""
CODE = "def run(job):\n    return {{'ok': True, 'version': '{ver}'}}\n"


def make_zip(path, pid="demoaddon", ver="0.1.0", nest="repo/plugins/", extra=None):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"{nest}{pid}/manifest.toml", MANIFEST.format(pid=pid, ver=ver))
        z.writestr(f"{nest}{pid}/__init__.py", CODE.format(ver=ver))
        z.writestr("repo/README.md", "a repository around the plug-in")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return path


class AddonInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "plugins")
        os.environ["TOSTEP_ADDON_DIR"] = self.dir

    def tearDown(self):
        os.environ.pop("TOSTEP_ADDON_DIR", None)
        registry.discover(fresh=True)
        shutil.rmtree(self.tmp, ignore_errors=True)
        sys.modules.pop("demoaddon", None)

    def ver_on_disk(self, pid="demoaddon"):
        with open(os.path.join(self.dir, pid, "manifest.toml")) as f:
            return [l for l in f if l.startswith("version")][0].split('"')[1]

    def test_new_install_is_found_and_runs(self):
        r = addons.install(make_zip(os.path.join(self.tmp, "a.zip")))
        self.assertTrue(r.ok, r.lines)
        self.assertTrue(any("start it again" in l for l in r.lines))
        reg = registry.discover(fresh=True)
        p = reg.plugins["demoaddon"]
        self.assertFalse(p.builtin)
        self.assertEqual(p.problem, "")
        self.assertIn("plugins folder", p.source)
        self.assertEqual(p.run_function()({}).get("version"), "0.1.0")

    def test_listing_names_the_tab(self):
        addons.install(make_zip(os.path.join(self.tmp, "a.zip")))
        rows = {p["id"]: p for p in addons.installed()[0]}
        self.assertIn("demoaddon", rows)
        self.assertIn("tab", rows["demoaddon"])
        self.assertEqual(rows["mesh2step"]["tabid"], "conv")

    def test_update_older_to_newer_and_same_version(self):
        addons.install(make_zip(os.path.join(self.tmp, "a.zip"), ver="0.1.0"))
        r = addons.install(make_zip(os.path.join(self.tmp, "b.zip"), ver="0.2.0-wip"))
        self.assertTrue(r.ok, r.lines)
        self.assertTrue(any("Replacing 0.1.0" in l for l in r.lines))
        self.assertEqual(self.ver_on_disk(), "0.2.0-wip")
        r = addons.install(make_zip(os.path.join(self.tmp, "c.zip"), ver="0.2.0-wip"))
        self.assertTrue(r.ok and any("Reinstalling" in l for l in r.lines), r.lines)
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith(".")], [])   # nothing left aside

    def test_downgrade_needs_force(self):
        addons.install(make_zip(os.path.join(self.tmp, "a.zip"), ver="0.3.0"))
        r = addons.install(make_zip(os.path.join(self.tmp, "b.zip"), ver="0.2.9"))
        self.assertFalse(r.ok)
        self.assertEqual(self.ver_on_disk(), "0.3.0")
        r = addons.install(make_zip(os.path.join(self.tmp, "b.zip"), ver="0.2.9"), force=True)
        self.assertTrue(r.ok, r.lines)
        self.assertEqual(self.ver_on_disk(), "0.2.9")

    def test_release_beats_its_wip(self):
        self.assertGreater(addons.version_key("0.2.0"), addons.version_key("0.2.0-wip"))
        self.assertGreater(addons.version_key("0.10.0"), addons.version_key("0.9.9"))

    def test_zip_slip_refused(self):
        z = make_zip(os.path.join(self.tmp, "bad.zip"), extra={"../../evil.txt": "x"})
        r = addons.install(z)
        self.assertFalse(r.ok)
        self.assertTrue(any("climbs out" in l for l in r.lines), r.lines)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "..", "evil.txt")))

    def test_builtin_id_refused(self):
        r = addons.install(make_zip(os.path.join(self.tmp, "m.zip"), pid="mesh2step", ver="9.9.9"))
        self.assertFalse(r.ok)
        self.assertTrue(any("built into" in l for l in r.lines), r.lines)

    def test_not_a_plugin(self):
        p = os.path.join(self.tmp, "x.zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("readme.txt", "hello")
        self.assertFalse(addons.install(p).ok)
        self.assertFalse(addons.install(os.path.join(self.tmp, "missing.zip")).ok)

    def test_folder_install_and_cli(self):
        src = os.path.join(self.tmp, "src")
        with zipfile.ZipFile(make_zip(os.path.join(self.tmp, "a.zip"))) as z:
            z.extractall(src)
        env = dict(os.environ, TOSTEP_ADDON_DIR=self.dir)
        out = subprocess.run([sys.executable, os.path.join(ROOT, "run_tostep.py"), "plugins", "install", src],
                             capture_output=True, text=True, env=env, timeout=300)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("Installed Demo demoaddon 0.1.0", out.stdout)
        lst = subprocess.run([sys.executable, os.path.join(ROOT, "run_tostep.py"), "plugins"],
                             capture_output=True, text=True, env=env, timeout=300)
        self.assertIn("demoaddon", lst.stdout)


class DropInBuiltinFolder(unittest.TestCase):
    """An add-on copied by hand into tostep/plugins/ is imported by its own name, not tostep.plugins.<id>."""

    def setUp(self):
        self.dst = os.path.join(registry.BUILTIN, "demodrop")
        self.tmp = tempfile.mkdtemp()
        os.environ["TOSTEP_ADDON_DIR"] = os.path.join(self.tmp, "plugins")
        os.makedirs(self.dst)
        with open(os.path.join(self.dst, "manifest.toml"), "w") as f:
            f.write(MANIFEST.format(pid="demodrop", ver="0.1.0"))
        with open(os.path.join(self.dst, "__init__.py"), "w") as f:
            f.write(CODE.format(ver="0.1.0"))

    def tearDown(self):
        shutil.rmtree(self.dst, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("TOSTEP_ADDON_DIR", None)
        sys.modules.pop("demodrop", None)
        registry.discover(fresh=True)

    def test_drop_in_loads(self):
        p = registry.discover(fresh=True).plugins["demodrop"]
        self.assertFalse(p.builtin)
        self.assertEqual(p.run_function()({}).get("ok"), True)

    def test_install_moves_the_stray_copy(self):
        r = addons.install(make_zip(os.path.join(self.tmp, "d.zip"), pid="demodrop", ver="0.2.0"))
        self.assertTrue(r.ok, r.lines)
        self.assertFalse(os.path.exists(self.dst))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "plugins", "demodrop", "manifest.toml")))


class ThreeMFWithoutLxml(unittest.TestCase):
    def test_project_file_with_components(self):
        v, f = threemf.read(os.path.join(DATA, "project_components.3mf"))
        self.assertEqual(len(f), 24)
        tri = v[f]
        vol = abs(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6
        self.assertAlmostEqual(vol, 800.0, places=3)
        np.testing.assert_allclose(v.min(0), [95, 95, 0], atol=1e-6)
        np.testing.assert_allclose(v.max(0), [110, 105, 8], atol=1e-6)

    def test_trimesh_uses_the_fallback(self):
        import trimesh
        loaders = trimesh.exchange.load.mesh_loaders
        old = loaders.get("3mf")
        try:
            threemf.install(force=True)
            m = trimesh.load(os.path.join(DATA, "project_components.3mf"), force="mesh")
            self.assertAlmostEqual(abs(m.volume), 800.0, places=3)
        finally:
            if old is not None:
                loaders["3mf"] = old

    def test_plain_box(self):
        import trimesh
        box = trimesh.creation.box((10, 20, 30))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            verts = "".join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a, b, c in box.vertices)
            tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in box.faces)
            z.writestr("3D/3dmodel.model",
                       '<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" unit="millimeter">'
                       f'<resources><object id="1" type="model"><mesh><vertices>{verts}</vertices>'
                       f'<triangles>{tris}</triangles></mesh></object></resources>'
                       '<build><item objectid="1"/></build></model>')
        buf.seek(0)
        v, f = threemf.read(buf)
        self.assertEqual(len(f), 12)
        np.testing.assert_allclose(v.max(0) - v.min(0), [10, 20, 30])


if __name__ == "__main__":
    unittest.main()
