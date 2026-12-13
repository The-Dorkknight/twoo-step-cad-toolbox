/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   The engine for every tool page: Pyodide (Python in WebAssembly) in a worker, so the page stays alive while a job runs.
   in : {t:"init", pid, base, packages, wheels, optional, zip}      {t:"run", pid, name, buf, params}
   out: {t:"stage", text, pct}  {t:"ready", describe, info, loaded}  {t:"log", s}  {t:"prog", f}
        {t:"done", result, step, preview, meshPreview, times}  {t:"error", s}                                   */
let py = null;
const say = (text, pct) => postMessage({ t: "stage", text, pct });
const now = () => performance.now();

async function init(m) {
  say("Starting Python", 2);
  importScripts(m.base + "pyodide.js");
  py = await loadPyodide({ indexURL: m.base });
  /* OpenCascade first: its 100 MB+ library needs one big free block of memory, which the other packages would fragment. */
  say("Loading micropip", 4);
  await py.loadPackage("micropip");
  say("Installing OpenCascade and trimesh", 8);
  py.globals.set("WHEELS", py.toPy(m.wheels));
  await py.runPythonAsync("import micropip\nawait micropip.install(list(WHEELS), deps=False)");
  for (let i = 0; i < m.packages.length; i++) {
    say("Loading " + m.packages[i], 40 + Math.round(40 * i / m.packages.length));
    await py.loadPackage(m.packages[i]);
  }
  const loaded = [];
  for (const o of m.optional || []) {                         // speed-ups: used when they install, skipped when not
    say("Optional: " + o.name, 82);
    try { py.globals.set("OPT", o.url); await py.runPythonAsync("await micropip.install(OPT, deps=False)\nimport " + o.name); loaded.push(o.name); }
    catch (e) { postMessage({ t: "log", s: "(optional " + o.name + " not used: " + String(e.message || e).split("\n").pop() + ")" }); }
  }
  say("Unpacking the toolbox", 90);
  const r = await fetch(m.zip);
  py.FS.mkdirTree("/tostep-lib");
  py.unpackArchive(await r.arrayBuffer(), "zip", { extractDir: "/tostep-lib" });
  py.globals.set("LOADED", py.toPy(loaded));
  await py.runPythonAsync("import sys\nsys.path.insert(0, '/tostep-lib')\nsys.path.insert(0, '/tostep-lib/shims')\nimport web_entry\nweb_entry.prepare(tuple(LOADED))");
  say("Checking OpenCascade", 96);
  const info = await py.runPythonAsync("import OCP, trimesh, numpy\nf'OCP ok, trimesh {trimesh.__version__}, numpy {numpy.__version__}'");
  py.globals.set("PID", m.pid);
  const describe = py.runPython("web_entry.describe(PID)");
  postMessage({ t: "ready", info: String(info), describe: JSON.parse(describe), loaded });
}

async function run(m) {
  const ext = (m.name.match(/\.[A-Za-z0-9]+$/) || [".bin"])[0].toLowerCase();
  const src = "/work/in" + ext, out = "/work/out.step";
  py.FS.mkdirTree("/work");
  try { py.FS.unlink(out); } catch (e) { /* not there */ }
  py.FS.writeFile(src, new Uint8Array(m.buf));
  py.globals.set("jslog", (s) => postMessage({ t: "log", s: String(s) }));
  py.globals.set("jsprog", (f) => postMessage({ t: "prog", f: Number(f) }));
  py.globals.set("PID", m.pid); py.globals.set("SRC", src); py.globals.set("PARAMS", m.params || "{}");
  const t0 = now();
  const result = JSON.parse(await py.runPythonAsync("web_entry.run(PID, SRC, '/work/out.step', PARAMS, log=jslog, progress=jsprog)"));
  const t1 = now();
  let step = null, preview = null, meshPreview = null;
  try { step = py.FS.readFile(out); } catch (e) { /* the job wrote nothing */ }
  if (step && m.preview !== false) {
    try { preview = JSON.parse(py.runPython("web_entry.preview('/work/out.step')")); } catch (e) { postMessage({ t: "log", s: "(preview failed: " + e.message + ")" }); }
    if (m.meshPreview) {
      try { py.globals.set("UNITS_SCALE", m.scale || 1); meshPreview = JSON.parse(py.runPython("web_entry.preview(SRC, 'mesh', UNITS_SCALE)")); } catch (e) { /* the original is optional */ }
    }
  }
  const t2 = now();
  postMessage({ t: "done", result, step: step ? step.buffer : null, preview, meshPreview,
                times: { job: (t1 - t0) / 1000, preview: (t2 - t1) / 1000 } }, step ? [step.buffer] : []);
  try { py.FS.unlink(src); } catch (e) { /* tidy only */ }
}

onmessage = async (e) => {
  try {
    if (e.data.t === "init") await init(e.data);
    else if (e.data.t === "run") await run(e.data);
  } catch (err) {
    postMessage({ t: "error", s: String((err && err.message) || err) });
  }
};
