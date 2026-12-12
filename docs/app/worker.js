/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   The engine: Pyodide (Python in WebAssembly) in a worker, so the page stays alive while a part converts.
   Messages in : {t:"init", base, packages, wheels, zip}   {t:"convert", name, buf, preset, units}
   Messages out: {t:"stage", text, pct}  {t:"ready", presets}  {t:"log", s}  {t:"prog", f}  {t:"done", ...}  {t:"error", s}  */
let py = null;
const say = (text, pct) => postMessage({ t: "stage", text, pct });

async function init(m) {
  say("Starting Python", 2);
  importScripts(m.base + "pyodide.js");
  py = await loadPyodide({ indexURL: m.base });
  const names = m.packages;
  for (let i = 0; i < names.length; i++) {
    say("Loading " + names[i], 5 + Math.round(55 * i / names.length));
    await py.loadPackage(names[i]);
  }
  say("Loading micropip", 62);
  await py.loadPackage("micropip");
  say("Installing OpenCascade and trimesh", 66);
  py.globals.set("WHEELS", py.toPy(m.wheels));
  await py.runPythonAsync("import micropip\nawait micropip.install(list(WHEELS), deps=False)");
  say("Unpacking the converter", 90);
  const r = await fetch(m.zip);
  py.FS.mkdirTree("/tostep-lib");
  py.unpackArchive(await r.arrayBuffer(), "zip", { extractDir: "/tostep-lib" });
  await py.runPythonAsync("import sys\nsys.path.insert(0, '/tostep-lib')\nsys.path.insert(0, '/tostep-lib/shims')\nimport web_entry\nweb_entry.prepare()");
  say("Checking OpenCascade", 96);
  const info = await py.runPythonAsync("import OCP, trimesh, numpy, scipy\nf'OCP ok, trimesh {trimesh.__version__}, numpy {numpy.__version__}'");
  const pre = py.runPython("import json\njson.dumps(web_entry.presets())");
  postMessage({ t: "ready", info: String(info), presets: JSON.parse(pre) });
}

async function convert(m) {
  const ext = (m.name.match(/\.[A-Za-z0-9]+$/) || [".stl"])[0].toLowerCase();
  py.FS.mkdirTree("/work");
  py.FS.writeFile("/work/in" + ext, new Uint8Array(m.buf));
  py.globals.set("jslog", (s) => postMessage({ t: "log", s: String(s) }));
  py.globals.set("jsprog", (f) => postMessage({ t: "prog", f: Number(f) }));
  py.globals.set("PRESET", m.preset);
  py.globals.set("UNITS", m.units);
  py.globals.set("SRC", "/work/in" + ext);
  const summary = await py.runPythonAsync("web_entry.convert(SRC, '/work/out.step', PRESET, UNITS, log=jslog, progress=jsprog)");
  const out = py.FS.readFile("/work/out.step");
  postMessage({ t: "done", summary: String(summary), step: out.buffer }, [out.buffer]);
  try { py.FS.unlink("/work/in" + ext); py.FS.unlink("/work/out.step"); } catch (e) { /* tidy only */ }
}

onmessage = async (e) => {
  try {
    if (e.data.t === "init") await init(e.data);
    else if (e.data.t === "convert") await convert(e.data);
  } catch (err) {
    postMessage({ t: "error", s: String((err && err.message) || err) });
  }
};
