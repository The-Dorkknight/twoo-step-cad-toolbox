# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""The browser toolbox (docs/app/): the hub, one page per tool, the warning window with each tool's dependency list, the progress
bar, Yes / No, shared parts downloaded once, the 3D preview, and the Python side of every tool under a browser's limits.

The real engine (Pyodide, OpenCascade as WebAssembly) comes from CDNs and is not reachable in tests. The pages have a test mode
(?mock=1): made-up files to download and a stand-in worker that answers with real data made here by the Python side (the tool's
settings, a real 3D preview of a real STEP), so everything but the WebAssembly itself is exercised.
Browser tests are skipped when Playwright or its Chromium is not installed.
"""
import json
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

CFG = json.load(open(os.path.join(APP, "tools.json"), encoding="utf-8"))
MODULE = {"opencv-python": "cv2"}                      # Pyodide package name -> the module it gives
THIRD_PARTY = {"numpy", "scipy", "shapely", "networkx", "lxml", "cv2", "trimesh", "PIL", "pyfqmr", "mapbox_earcut", "manifold3d",
               "matplotlib", "skimage", "sklearn", "psutil", "segno", "embreex", "xxhash", "rtree"}


def samples(tmp):
    """One input per tool, made here."""
    import trimesh
    stl = os.path.join(tmp, "c.stl")
    trimesh.creation.cylinder(radius=10, height=20, sections=48).export(stl)
    csg = os.path.join(tmp, "p.csg")
    open(csg, "w").write("difference() {\n cube(size = [20, 20, 10], center = false);\n multmatrix([[1,0,0,10],[0,1,0,10],[0,0,1,0],[0,0,0,1]]) {\n"
                         "  cylinder($fn = 32, $fa = 12, $fs = 2, h = 30, r1 = 4, r2 = 4, center = true);\n }\n}\n")
    return {"mesh2step": stl, "jetwash": None, "cad2step": None, "scad2step": csg,
            "image2step": os.path.join(ROOT, "examples", "plate-on-token-sheet-simulated.jpg")}


RUNNER = r'''
import json, os, sys, threading, subprocess
pid, src, out, lib, allow = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], set(sys.argv[5].split(","))
for m in %r: 
    if m not in allow: sys.modules[m] = None              # only what tools.json says this tool downloads
def _no(*a, **k): raise RuntimeError("can't start new thread")
threading.Thread.start = _no                              # Pyodide: no threads
def _nosub(*a, **k): raise OSError("no processes in a browser")
subprocess.Popen = _nosub; subprocess.run = _nosub        # ... and no programs
sys.path.insert(0, os.path.join(lib, "shims")); sys.path.insert(0, lib)
import web_entry; web_entry.prepare()
import tostep; assert os.path.dirname(tostep.__file__).startswith(lib)
r = json.loads(web_entry.run(pid, src, out, "{}", log=lambda s: None))
pv = json.loads(web_entry.preview(out))
d = json.loads(web_entry.describe(pid))
print(json.dumps({"ok": r["ok"], "summary": r["summary"], "tris": pv["tris"], "params": len(d["params"])}))
''' % (sorted(THIRD_PARTY),)


class Bundle(unittest.TestCase):
    """The packed toolbox converts with nothing but what each tool's page downloads, and with a browser's limits."""

    @classmethod
    def setUpClass(cls):
        import build_web_app
        cls.tmp = tempfile.mkdtemp()
        z, n = build_web_app.build(os.path.join(cls.tmp, "tostep.zip"))
        cls.names = zipfile.ZipFile(z).namelist()
        cls.lib = os.path.join(cls.tmp, "lib")
        zipfile.ZipFile(z).extractall(cls.lib)
        cls.inputs = samples(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_contents(self):
        self.assertIn("web_entry.py", self.names)
        self.assertIn("shims/rtree/index.py", self.names)
        self.assertFalse([x for x in self.names if "frontends" in x or "/bin/" in x], "desktop-only parts must stay out")
        self.assertFalse([x for x in self.names if "plugins/hardpoint/" in x], "hardpoint is desktop-only")
        self.assertEqual(sorted(t["id"] for t in CFG["tools"]), sorted(__import__("importlib").import_module("build_web_app").WEB_TOOLS))

    def _run(self, pid, src):
        t = next(x for x in CFG["tools"] if x["id"] == pid)
        allow = {MODULE.get(p, p) for p in t["packages"]} | set(t["wheels"]) | {"rtree"}
        out = os.path.join(self.tmp, pid + ".step")
        r = subprocess.run([sys.executable, "-I", "-c", RUNNER, pid, src, out, self.lib, ",".join(sorted(allow))],
                           capture_output=True, text=True, cwd=self.tmp, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        res = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertTrue(res["ok"], res["summary"])
        self.assertGreater(res["tris"], 0, "the 3D preview must have triangles")
        self.assertGreater(res["params"], 0)
        self.assertGreater(os.path.getsize(out), 500)
        return out

    def test_each_tool_with_only_its_own_downloads(self):
        step = self._run("mesh2step", self.inputs["mesh2step"])
        for pid in ("jetwash", "cad2step"):
            with self.subTest(pid):
                self._run(pid, step)
        for pid in ("image2step", "scad2step"):
            with self.subTest(pid):
                self._run(pid, self.inputs[pid])

    def test_the_committed_zip_and_pages_are_current(self):
        import build_web_app
        self.assertTrue(build_web_app.check(), "stale docs/app: run python3 tools/build_web_app.py")
        for t in CFG["tools"]:
            html = open(os.path.join(APP, t["page"], "index.html"), encoding="utf-8").read()
            self.assertIn('data-tool="%s"' % t["id"], html)

    def test_the_rtree_stand_in_gives_the_same_answers_as_the_real_package(self):
        import numpy as np
        try:
            import rtree.index as real
        except ImportError:
            self.skipTest("the real rtree is not installed")
        import importlib.util
        spec = importlib.util.spec_from_file_location("shim_index", os.path.join(APP, "shims", "rtree", "index.py"))
        shim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shim)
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
        Quiet.hits[self.path.split("?")[0]] = Quiet.hits.get(self.path.split("?")[0], 0) + 1
        if self.path.startswith("/app/mock/") and self.path.endswith(".bin"):     # a slow download, so the bar has something to show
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


MOCK_WORKER = r'''
let D = null;
onmessage = async (e) => {
  const m = e.data;
  if (!D) D = await (await fetch("../mock/data.json")).json();
  if (m.t === "init") {
    for (const [s, p] of [["Starting Python", 5], ["Loading numpy", 40], ["Installing OpenCascade and trimesh", 70]]) { postMessage({t: "stage", text: s, pct: p}); await new Promise(r => setTimeout(r, 30)); }
    postMessage({t: "ready", info: "mock", describe: D.describe[m.pid], loaded: []});
  } else if (m.t === "run") {
    postMessage({t: "log", s: "mock run of " + m.pid + " with " + Object.keys(JSON.parse(m.params)).length + " settings"});
    postMessage({t: "prog", f: 0.5});
    const step = new TextEncoder().encode("ISO-10303-21; mock").buffer;
    postMessage({t: "done", result: {ok: true, summary: "Faces in STEP: 3 (mock)", seconds: 0.1}, step, preview: D.preview,
                 meshPreview: m.meshPreview ? D.mesh : null, times: {job: 0.1, preview: 0.05}}, [step]);
  }
};
'''


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        site = os.path.join(cls.tmp, "site")
        shutil.copytree(APP, os.path.join(site, "app"), ignore=shutil.ignore_patterns("__pycache__", "shims"))
        shutil.copytree(os.path.join(ROOT, "docs", "images"), os.path.join(site, "images"))
        mock = os.path.join(site, "app", "mock")
        os.makedirs(mock)
        def blob(name, n):
            with open(os.path.join(mock, name), "wb") as fh:
                fh.write(os.urandom(n))
            return {"url": "mock/" + name, "expect": n}
        mb = 1048576
        lst = {"groups": [{"label": "Python runtime (mock)", "files": [blob("py.bin", 3 * mb)]},
                          {"label": "NumPy (mock)", "files": [blob("np.bin", 2 * mb)]},
                          {"label": "OpenCascade (mock)", "files": [blob("ocp.bin", 4 * mb)], "wheel": True}],
               "extra": {"mesh2step": [{"label": "Shapely (mock)", "files": [blob("shp.bin", 2 * mb)]}],
                         "image2step": [{"label": "OpenCV (mock)", "files": [blob("cv.bin", 2 * mb)]}]}}
        json.dump(lst, open(os.path.join(mock, "list.json"), "w"))
        open(os.path.join(mock, "worker.js"), "w").write(MOCK_WORKER)
        # real data from the Python side: each tool's settings and a real preview of a real STEP
        sys.path.insert(0, os.path.join(APP, "shims"))
        sys.path.insert(0, APP)
        import web_entry
        tmp_in = samples(cls.tmp)
        step = os.path.join(cls.tmp, "c.step")
        web_entry.run("mesh2step", tmp_in["mesh2step"], step, json.dumps({"engine": "ladder"}), log=lambda s: None)
        data = {"describe": {t["id"]: json.loads(web_entry.describe(t["id"])) for t in CFG["tools"]},
                "preview": json.loads(web_entry.preview(step)), "mesh": json.loads(web_entry.preview(tmp_in["mesh2step"], "mesh"))}
        sys.path.remove(APP)
        sys.path.remove(os.path.join(APP, "shims"))
        json.dump(data, open(os.path.join(mock, "data.json"), "w"))
        cls.stl = tmp_in["mesh2step"]
        handler = lambda *a, **k: Quiet(*a, directory=site, **k)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d/app/" % cls.httpd.server_address[1]
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
        except Exception as e:                          # pragma: no cover
            cls.pw.stop()
            raise unittest.SkipTest("no Chromium: %s" % e)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def page(self):
        ctx = self.browser.new_context(viewport={"width": 1000, "height": 900})
        p = ctx.new_page()
        p.errors = []
        p.on("pageerror", lambda e: p.errors.append(str(e)))
        return ctx, p

    def bins(self):
        return sum(v for k, v in Quiet.hits.items() if k.endswith(".bin"))

    def test_hub_lists_the_web_tools_and_not_hardpoints(self):
        Quiet.hits.clear()
        ctx, p = self.page()
        p.goto(self.base + "index.html?mock=1")
        p.wait_for_selector("#card-mesh2step")
        tabs = p.inner_text("#tabs")
        for t in CFG["tools"]:
            self.assertIn(t["short"], tabs)
            self.assertTrue(p.is_visible("#card-" + t["id"]))
        self.assertNotIn("Hardpoint", tabs + p.inner_text("#cards"))
        self.assertIn("OpenCascade", p.inner_text("#card-cad2step"))
        self.assertIn("OpenCV", p.inner_text("#card-image2step"))
        self.assertEqual(self.bins(), 0, "the hub downloads nothing")
        self.assertEqual(p.errors, [])
        ctx.close()

    def test_tool_page_warning_download_run_preview_and_second_tool(self):
        ctx, p = self.page()
        p.goto(self.base + "stl2step/?mock=1")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        p.wait_for_function("document.getElementById('gtotal').textContent.length > 0", timeout=15000)
        gate = p.inner_text("#gate")
        for words in ("Download STL → STEP?", "Python runtime (mock)", "NumPy (mock)", "OpenCascade (mock)", "Shapely (mock)",
                      "To download now: 11 MB", "200 MB", "1 GB"):
            self.assertIn(words, gate)
        self.assertEqual(p.inner_text("#gdeps").count("to download"), 4)
        Quiet.hits.clear()
        p.click("#gyes")
        widths = []
        for _ in range(400):
            w = p.evaluate("document.querySelector('#lbar > i').style.width")
            if w:
                widths.append(float(w.rstrip("%")))
            if p.is_visible("#tool"):
                break
            time.sleep(0.05)
        self.assertTrue(p.is_visible("#tool"))
        dl = [w for w in widths if w > 0]
        self.assertGreater(len(set(dl)), 3, "the bar must move in steps")
        self.assertEqual(self.bins(), 4)
        # settings: presets with Draft chosen; the manifest's settings filled in from it
        self.assertTrue(p.is_checked("#presets input[value=draft]"))
        self.assertEqual(p.input_value("#o-engine"), "ladder")
        # the desktop's mode pictures and load / quality lights, one set per preset
        self.assertEqual(p.locator("#presets svg").count(), 4)
        self.assertEqual(p.locator("#presets .bb").count(), 4)
        self.assertEqual(p.locator("#presets .bb u.r i.on").count(), 1 + 2 + 4 + 8)     # Draft, Quick, Standard, Fine lights (1,2,4,8 of 8)
        # run, then the preview
        p.set_input_files("#file", self.stl)
        p.click("#go")
        p.wait_for_selector("#viewwrap:not([hidden])", timeout=15000)
        time.sleep(0.4)
        lit = p.evaluate("""() => { const g = document.getElementById('gl'), c = document.createElement('canvas'); c.width = g.width; c.height = g.height;
            const x = c.getContext('2d'); x.drawImage(g, 0, 0); const d = x.getImageData(0, 0, c.width, c.height).data; let n = 0;
            for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - 32) + Math.abs(d[i+1] - 36) + Math.abs(d[i+2] - 43) > 30) n++; return n; }""")
        self.assertGreater(lit, 2000, "the 3D preview must draw the part")
        self.assertIn("flat", p.inner_text("#vinfo"))
        self.assertTrue(p.is_visible("#vmesh"), "an STL input offers the original mesh too")
        p.click("#vmesh")
        p.wait_for_function("document.getElementById('vinfo').textContent.includes('original mesh')", timeout=5000)
        self.assertIn("Where the time went", p.inner_text("#times"))
        self.assertTrue(p.get_attribute("#dl", "download").endswith(".step"))
        # second tool: the shared parts are already here, only its own part is new
        p.goto(self.base + "image2step/?mock=1")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        p.wait_for_function("document.getElementById('gtotal').textContent.length > 0", timeout=15000)
        gate = p.inner_text("#gate")
        self.assertEqual(p.inner_text("#gdeps").count("already here"), 3)
        self.assertIn("OpenCV (mock)", gate)
        self.assertIn("To download now: 2.0 MB", gate)
        # a tool whose parts are all here: no question, no download
        Quiet.hits.clear()
        p.goto(self.base + "jetwash/?mock=1")
        p.wait_for_selector("#tool:not([hidden])", timeout=15000)
        self.assertTrue(p.is_hidden("#gate"))
        self.assertTrue(p.is_hidden("#presets"), "presets are mesh2step's only")
        self.assertEqual(self.bins(), 0)
        # remove everything
        p.once("dialog", lambda d: d.accept())
        p.click("#wipe")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        self.assertEqual(p.evaluate("caches.open('twoo-step-web-v1').then(c => c.keys()).then(k => k.length)"), 0)
        self.assertEqual(p.errors, [])
        ctx.close()

    def test_a_second_open_page_waits_instead_of_running_out_of_memory(self):
        ctx, p = self.page()
        p.goto(self.base + "stl2step/?mock=1")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        p.click("#gyes")
        p.wait_for_selector("#tool:not([hidden])", timeout=30000)
        q = ctx.new_page()                                   # same browser, another tab: the engine is taken
        q.goto(self.base + "stl2step/?mock=1")
        q.wait_for_function("document.body.innerText.includes('Another Twoo page has the engine open')", timeout=15000)
        self.assertIn("Close that tab", q.inner_text("body"))
        p.close()                                            # closing the first frees it; reload starts
        time.sleep(0.5)
        q.reload()
        q.wait_for_selector("#tool:not([hidden])", timeout=30000)
        ctx.close()

    def test_no_is_remembered_per_tool(self):
        ctx, p = self.page()
        p.goto(self.base + "cad2step/?mock=1")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        Quiet.hits.clear()
        p.click("#gno")
        p.wait_for_selector("#declined:not([hidden])")
        self.assertEqual(self.bins(), 0)
        p.reload()
        p.wait_for_selector("#declined:not([hidden])")
        self.assertTrue(p.is_hidden("#gate"))
        p.goto(self.base + "scad2step/?mock=1")              # another tool still asks
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        p.goto(self.base + "cad2step/?mock=1")
        p.click("#again")
        p.wait_for_selector("#gate:not([hidden])", timeout=15000)
        ctx.close()


if __name__ == "__main__":
    unittest.main()
