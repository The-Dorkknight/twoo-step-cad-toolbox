# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""The browser page (docs/app/): the download warning, the progress bar, Yes / No, and that a second visit does not download again.

The real engine (Pyodide, OpenCascade as WebAssembly) comes from CDNs and is not reachable in tests, so the page has a test
mode (?mock=1) that downloads a few made-up files instead and skips the engine. The Python half is tested with the same
limits a browser tab has (no threads, no psutil, no rtree): see WebEntry below.
Skipped when Playwright or its Chromium is not installed.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "docs", "app")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                    # pragma: no cover
    sync_playwright = None


class BundleAndEntry(unittest.TestCase):
    def test_the_zip_alone_converts_a_cylinder_with_browser_limits(self):
        import build_web_app
        import trimesh
        tmp = tempfile.mkdtemp()
        z, n = build_web_app.build(os.path.join(tmp, "tostep.zip"))
        self.assertGreater(n, 30)
        names = zipfile.ZipFile(z).namelist()
        self.assertIn("web_entry.py", names)
        self.assertIn("shims/rtree/index.py", names)
        self.assertFalse([x for x in names if "frontends" in x or "/bin/" in x], "desktop-only parts must stay out")
        lib = os.path.join(tmp, "lib")
        zipfile.ZipFile(z).extractall(lib)
        stl = os.path.join(tmp, "c.stl")
        trimesh.creation.cylinder(radius=10, height=20, sections=48).export(stl)
        code = (
            "import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
            "import threading\n"
            "def _no(self,*a,**k): raise RuntimeError(\"can't start new thread\")\n"        # Pyodide: no threads
            "threading.Thread.start = _no\n"
            "import web_entry; web_entry.prepare()\n"
            "import tostep; import os; assert os.path.dirname(tostep.__file__).startswith(%r)\n"
            "import rtree; assert 'shim' in rtree.__version__\n"
            "print(web_entry.convert(%r, %r, 'quick', log=lambda s: None))\n"
        ) % (os.path.join(lib, "shims"), lib, lib, stl, os.path.join(tmp, "c.step"))
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=tmp, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn("Closed solid: yes", r.stdout)
        self.assertTrue(os.path.getsize(os.path.join(tmp, "c.step")) > 1000)

    def test_the_committed_zip_is_current(self):
        """docs/app/tostep.zip is what the page downloads; it must hold the files as they are now (python3 tools/build_web_app.py)."""
        import build_web_app
        self.assertTrue(build_web_app.check(), "stale or missing docs/app/tostep.zip: run python3 tools/build_web_app.py")

    def test_the_rtree_stand_in_gives_the_same_answers_as_the_real_package(self):
        import numpy as np
        try:
            import rtree.index as real
        except ImportError:
            self.skipTest("the real rtree is not installed")
        sys.path.insert(0, os.path.join(APP, "shims"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("shim_index", os.path.join(APP, "shims", "rtree", "index.py"))
        shim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shim)
        sys.path.remove(os.path.join(APP, "shims"))
        rng = np.random.default_rng(3)
        lo = rng.uniform(-10, 10, (400, 3))
        bounds = np.hstack([lo, lo + rng.uniform(0.1, 3, (400, 3))])
        mk = lambda mod: mod.Index(zip(range(400), bounds, [None] * 400), properties=mod.Property(dimension=3))
        a, b = mk(real), mk(shim)
        for _ in range(60):
            q = rng.uniform(-10, 10, 3)
            box = np.concatenate([q - 2, q + 2])
            self.assertEqual(sorted(a.intersection(box)), sorted(b.intersection(box)))


class Quiet(SimpleHTTPRequestHandler):
    hits = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        Quiet.hits[self.path] = Quiet.hits.get(self.path, 0) + 1
        if self.path.startswith("/mock/") and self.path.endswith(".bin"):       # a slow download, so the bar has something to show
            data = open(self.translate_path(self.path), "rb").read()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            for i in range(0, len(data), 262144):
                self.wfile.write(data[i:i + 262144])
                self.wfile.flush()
                time.sleep(0.02)
            return
        return super().do_GET()


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        site = os.path.join(cls.tmp, "site")
        shutil.copytree(APP, site, ignore=shutil.ignore_patterns("__pycache__", "shims"))
        os.makedirs(os.path.join(site, "mock"))
        import json
        files = []
        for i in range(4):
            n = "f%d.bin" % i
            with open(os.path.join(site, "mock", n), "wb") as fh:
                fh.write(os.urandom(3 * 1048576))
            files.append({"url": "mock/" + n, "expect": 3 * 1048576})
        json.dump(files, open(os.path.join(site, "mock", "list.json"), "w"))
        handler = lambda *a, **k: Quiet(*a, directory=site, **k)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/index.html?mock=1" % cls.httpd.server_address[1]
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                          # pragma: no cover
            cls.pw.stop()
            raise unittest.SkipTest("no Chromium: %s" % e)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_warning_yes_progress_cache_and_second_visit(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(self.url)
        page.wait_for_selector("#gate:not([hidden])", timeout=15000)
        text = page.inner_text("#gate")
        self.assertIn("200 MB", text)
        self.assertIn("1 GB", text)
        self.assertIn("plus the libraries", text)
        self.assertTrue(page.is_visible("#gyes") and page.is_visible("#gno"))
        self.assertTrue(page.is_hidden("#tool"))
        Quiet.hits.clear()
        page.click("#gyes")
        widths = []
        for _ in range(400):                                # watch the bar fill
            w = page.evaluate("document.querySelector('#lbar > i').style.width")
            if w:
                widths.append(float(w.rstrip("%")))
            if page.is_visible("#tool"):
                break
            time.sleep(0.05)
        self.assertTrue(page.is_visible("#tool"), "the tool must appear after the download")
        self.assertEqual(widths[-1], 100.0)
        self.assertEqual(widths, sorted(widths), "the bar must never go backwards")
        self.assertGreater(len(set(widths)), 3, "the bar must move in steps, not jump")
        self.assertEqual(page.evaluate("caches.open('twoo-step-web-v1').then(c => c.keys()).then(k => k.length)"), 4)
        first = sum(v for k, v in Quiet.hits.items() if k.endswith(".bin"))
        self.assertGreaterEqual(first, 4)
        # second visit: no question, no download
        Quiet.hits.clear()
        page.reload()
        page.wait_for_selector("#tool:not([hidden])", timeout=15000)
        self.assertTrue(page.is_hidden("#gate"))
        self.assertEqual(sum(v for k, v in Quiet.hits.items() if k.endswith(".bin")), 0, "a second visit must not download again")
        # remove the downloaded data
        page.once("dialog", lambda d: d.accept())
        page.click("#wipe")
        page.wait_for_selector("#gate:not([hidden])", timeout=15000)
        self.assertEqual(page.evaluate("caches.keys().then(k => k.length)"), 0)
        self.assertEqual(errors, [])
        ctx.close()

    def test_no_downloads_nothing_and_is_remembered(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.goto(self.url)
        page.wait_for_selector("#gate:not([hidden])", timeout=15000)
        Quiet.hits.clear()
        page.click("#gno")
        page.wait_for_selector("#declined:not([hidden])")
        self.assertTrue(page.is_hidden("#gate") and page.is_hidden("#tool") and page.is_hidden("#loading"))
        self.assertIn("desktop version", page.inner_text("#declined"))
        self.assertEqual(sum(v for k, v in Quiet.hits.items() if k.endswith(".bin")), 0)
        page.reload()                                       # the answer is remembered: no second question
        page.wait_for_selector("#declined:not([hidden])")
        self.assertTrue(page.is_hidden("#gate"))
        page.click("#again")                                # but it can be changed
        page.wait_for_selector("#gate:not([hidden])", timeout=15000)
        ctx.close()


if __name__ == "__main__":
    unittest.main()
