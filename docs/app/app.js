/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   The page: the download warning (yes / no), the download with a real progress bar, then the converter. */
"use strict";
const APP_VERSION = "0.12.9-wip";
const CACHE = "twoo-step-web-v1";                       // the same name as in sw.js
const KEY_OK = "twoo-web-ready", KEY_SIZES = "twoo-web-sizes", KEY_NO = "twoo-web-declined";
const PYO = "0.29.3";                                   // Pyodide release (Python 3.13); ABI pyodide_2025_0
const PYO_BASE = "https://cdn.jsdelivr.net/pyodide/v" + PYO + "/full/";
// OpenCascade for the browser: Yeicor's OCP.wasm builds, same ABI as the Pyodide above (see docs/research/IN_THE_BROWSER.md).
const OCP_WHEEL = "https://yeicor.github.io/OCP.wasm/cadquery-ocp/cadquery_ocp-7.9.3.0-cp313-cp313-pyodide_2025_0_wasm32.whl";
const PACKAGES = ["numpy", "scipy", "shapely", "networkx", "lxml", "opencv-python"];
const EXPECT_MB = { ocp: 110, other: 6 };               // only used when a server does not tell us a size
const MOCK = new URLSearchParams(location.search).get("mock");   // tests: a made-up list of files, no engine

const $ = (id) => document.getElementById(id);
const mb = (n) => n >= 1073741824 ? (n / 1073741824).toFixed(1) + " GB" : (n / 1048576).toFixed(n > 10485760 ? 0 : 1) + " MB";
const sizes = () => { try { return JSON.parse(localStorage.getItem(KEY_SIZES) || "{}"); } catch (e) { return {}; } };
const store = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } };
const load = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
let worker = null, aborter = null;

/* ---------- what has to be downloaded ---------- */
async function cachedJson(url) {
  const c = await caches.open(CACHE);
  let r = await c.match(url);
  if (!r) { r = await fetch(url); if (!r.ok) throw new Error(url + " → " + r.status); await c.put(url, r.clone()); }
  return r.json();
}
async function assetList() {
  if (MOCK) return (await (await fetch("mock/list.json")).json()).map((a) => ({ url: new URL(a.url, location.href).href, expect: a.expect }));
  const lock = await cachedJson(PYO_BASE + "pyodide-lock.json");
  const want = new Set(), files = [];
  const add = (n) => {
    n = n.toLowerCase().replace(/_/g, "-"); const p = lock.packages[n];
    if (!p || want.has(n)) return; want.add(n); (p.depends || []).forEach(add); files.push(PYO_BASE + p.file_name);
  };
  PACKAGES.concat(["micropip"]).forEach(add);
  const core = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip"].map((f) => PYO_BASE + f);
  const tm = await cachedJson("https://pypi.org/pypi/trimesh/json");
  const wheel = tm.urls.find((u) => u.packagetype === "bdist_wheel");
  return core.concat(files, [OCP_WHEEL, wheel.url, new URL("tostep.zip", location.href).href]).map((u) => ({ url: u, expect: u === OCP_WHEEL ? EXPECT_MB.ocp * 1048576 : EXPECT_MB.other * 1048576 }));
}
async function isCached(list) {
  const c = await caches.open(CACHE);
  for (const a of list) if (!(await c.match(a.url))) return false;
  return true;
}

/* ---------- the download, with progress ---------- */
async function download(list, ui, signal) {
  const c = await caches.open(CACHE), known = sizes();
  // 1. sizes: a HEAD per file (cheap), so the bar is real
  ui.stage("Checking sizes", 0);
  await Promise.all(list.map(async (a) => {
    if (known[a.url]) { a.size = known[a.url]; return; }
    try { const r = await fetch(a.url, { method: "HEAD", signal }); a.size = +r.headers.get("content-length") || 0; } catch (e) { if (e.name === "AbortError") throw e; }
    if (!a.size) a.size = a.expect;
  }));
  const total = list.reduce((s, a) => s + a.size, 0);
  let done = 0; const t0 = performance.now();
  const bump = (n) => { done += n; ui.progress(done, total, (performance.now() - t0) / 1000); };
  ui.progress(0, total, 0);
  const queue = list.slice();
  async function one(a) {
    if (await c.match(a.url)) { bump(a.size); return; }
    for (let tries = 1; ; tries++) {
      let got = 0;
      try {
        const r = await fetch(a.url, { signal }); if (!r.ok) throw new Error(a.url.split("/").pop() + " → HTTP " + r.status);
        const rd = r.body.getReader(), chunks = [];
        for (;;) { const x = await rd.read(); if (x.done) break; chunks.push(x.value); got += x.value.length; bump(x.value.length); }
        await c.put(a.url, new Response(new Blob(chunks), { headers: { "content-type": r.headers.get("content-type") || "application/octet-stream", "content-length": String(got) } }));
        known[a.url] = got; store(KEY_SIZES, JSON.stringify(known));
        return;
      } catch (e) {
        done -= got;                                              // take this try's bytes back off the bar
        if (e.name === "AbortError" || tries >= 3) throw e;
        await new Promise((r) => setTimeout(r, 800 * tries));
      }
    }
  }
  const lanes = Math.min(3, queue.length);
  await Promise.all(Array.from({ length: lanes }, async () => { while (queue.length) await one(queue.shift()); }));
  return total;
}

/* ---------- the loading card ---------- */
const loadUI = {
  show(on) { $("loading").hidden = !on; },
  title(t, sub) { $("ltitle").textContent = t; $("lsub").textContent = sub || ""; },
  stage(t, pct) { $("lsub").textContent = t; if (pct != null) this.pct(pct); },
  pct(p) { p = Math.max(0, Math.min(100, p)); $("lpct").textContent = Math.floor(p) + "%"; $("lbar").firstElementChild.style.width = p + "%"; },
  progress(done, total, secs) {
    const p = total ? 100 * done / total : 0; this.pct(p);
    $("lsub").textContent = mb(done) + " of " + mb(total);
    const rate = secs > 1 ? done / secs : 0;
    $("ltime").textContent = rate ? mb(rate) + "/s" + (rate > 0 ? ", about " + Math.max(1, Math.round((total - done) / rate)) + " s left" : "") : "";
  },
  error(msg) { $("lerr").hidden = !msg; $("lerr").textContent = msg || ""; },
};

/* ---------- the warning window ---------- */
function ask() {
  return new Promise(async (resolve) => {
    const g = $("gate");
    try { const e = await navigator.storage.estimate(); if (e.quota) { const free = e.quota - e.usage;
      $("gquota").textContent = "This browser has room for about " + mb(free) + " here." + (free < 1.1 * 1073741824 ? " That is less than 1 GB, so the download may fail." : ""); } } catch (e) { /* no estimate */ }
    g.hidden = false;
    $("gyes").onclick = () => { g.hidden = true; resolve(true); };
    $("gno").onclick = () => { g.hidden = true; resolve(false); };
  });
}

/* ---------- start ---------- */
async function main() {
  if (!("serviceWorker" in navigator) || !window.caches || !window.Worker) {
    $("declined").hidden = false; $("declined").querySelector("h3").textContent = "This browser can't run the converter";
    $("declined").querySelector("p").textContent = "It needs service workers, the cache API and web workers (any current Chrome, Edge, Firefox or Safari). The desktop version works everywhere."; $("again").hidden = true; return;
  }
  await navigator.serviceWorker.register("sw.js"); await navigator.serviceWorker.ready;
  if (!navigator.serviceWorker.controller)       // first visit: wait (briefly) until the worker controls this page, so the engine's requests come from the kept copy
    await new Promise((r) => { navigator.serviceWorker.addEventListener("controllerchange", r, { once: true }); setTimeout(r, 3000); });
  let list = null;
  try { list = load(KEY_OK) === APP_VERSION && await assetList(); } catch (e) { list = null; }
  if (list && await isCached(list)) return startEngine(list, true);      // downloaded before: no question
  if (load(KEY_NO) === "1") { $("declined").hidden = false; return; }
  const yes = await ask();
  if (!yes) { store(KEY_NO, "1"); $("declined").hidden = false; return; }
  await fetchAndStart();
}
async function fetchAndStart() {
  localStorage.removeItem(KEY_NO); $("declined").hidden = true; loadUI.show(true); loadUI.error("");
  loadUI.title("Downloading the converter"); loadUI.pct(0);
  aborter = new AbortController();
  $("lcancel").textContent = "Stop"; $("lcancel").onclick = () => { aborter.abort(); };
  try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { /* optional */ }
  let list;
  try {
    list = await assetList();
    await download(list, loadUI, aborter.signal);
  } catch (e) {
    if (e.name === "AbortError") { loadUI.title("Stopped"); loadUI.error("Stopped. What was downloaded is kept; press Resume to carry on."); }
    else { loadUI.title("The download failed"); loadUI.error(String(e.message || e) + " — check the connection and press Resume."); }
    $("lcancel").textContent = "Resume"; $("lcancel").onclick = () => fetchAndStart(); return;
  }
  store(KEY_OK, APP_VERSION);
  await startEngine(list, false);
}

async function startEngine(list, cached) {
  loadUI.show(true); loadUI.error(""); loadUI.title(cached ? "Starting from your downloaded copy" : "Starting the converter"); loadUI.pct(0);
  $("lcancel").hidden = true; storeInfo();
  if (MOCK) { loadUI.pct(100); $("lbar").classList.add("ok"); loadUI.title("Ready (test mode)"); $("tool").hidden = false; return; }
  const t0 = performance.now(); const beat = setInterval(() => { $("ltime").textContent = "Working… " + Math.round((performance.now() - t0) / 1000) + " s (the first start of a freshly downloaded engine can take a minute on a slow computer)"; }, 1000);
  worker = new Worker("worker.js");
  worker.onmessage = (e) => {
    const m = e.data;
    if (m.t === "stage") loadUI.stage(m.text, m.pct);
    else if (m.t === "ready") { clearInterval(beat); loadUI.show(false); readyUI(m); }
    else if (m.t === "error") { clearInterval(beat); loadUI.title("The engine did not start"); loadUI.error(m.s); }
    else onRunMessage(m);
  };
  worker.onerror = (e) => { clearInterval(beat); loadUI.title("The engine did not start"); loadUI.error(e.message || "worker error"); };
  const wheels = list.map((a) => a.url).filter((u) => /\.whl$/.test(u));
  worker.postMessage({ t: "init", base: PYO_BASE, packages: PACKAGES, wheels, zip: list.find((a) => /tostep\.zip$/.test(a.url)).url });
}

/* ---------- the converter ---------- */
let chosen = null, stepUrl = null, runTimer = null;
function readyUI(m) {
  $("tool").hidden = false;
  const box = $("presets"); box.innerHTML = "";
  const def = "quick";
  m.presets.filter((p) => typeof p === "object").forEach((p) => {
    const l = document.createElement("label");
    l.innerHTML = '<input type="radio" name="pr" value="' + p.id + '"' + (p.id === def ? " checked" : "") + '><span><b>' + p.name + '</b><small class="mut">' + p.tag + '</small></span>';
    l.title = p.line; box.appendChild(l);
  });
}
function pick(f) {
  if (!f) return; chosen = f; $("fileinfo").textContent = f.name + " · " + mb(f.size); $("go").disabled = false;
  if (f.size > 60 * 1048576) $("fileinfo").textContent += " — large for a browser tab; the desktop version copes better";
}
$("dz").onclick = () => $("file").click();
$("file").onchange = (e) => pick(e.target.files[0]);
$("dz").ondragover = (e) => { e.preventDefault(); $("dz").classList.add("on"); };
$("dz").ondragleave = () => $("dz").classList.remove("on");
$("dz").ondrop = (e) => { e.preventDefault(); $("dz").classList.remove("on"); pick(e.dataTransfer.files[0]); };
$("go").onclick = async () => {
  if (!chosen || !worker) return;
  $("go").disabled = true; $("runcard").hidden = false; $("result").hidden = true; $("log").textContent = "";
  $("rtitle").textContent = "Working…"; $("rbar").firstElementChild.style.width = "2%"; $("rbar").classList.remove("ok");
  const t0 = performance.now(); clearInterval(runTimer);
  runTimer = setInterval(() => { $("relapsed").textContent = Math.round((performance.now() - t0) / 1000) + " s"; }, 500);   // the life sign
  worker.postMessage({ t: "convert", name: chosen.name, buf: await chosen.arrayBuffer(), preset: (document.querySelector("input[name=pr]:checked") || {}).value || "quick", units: $("units").value });
};
function onRunMessage(m) {
  if (m.t === "log") { const l = $("log"); l.textContent += m.s + "\n"; l.scrollTop = l.scrollHeight; }
  else if (m.t === "prog") $("rbar").firstElementChild.style.width = Math.max(2, Math.min(100, 100 * m.f)) + "%";
  else if (m.t === "done") {
    clearInterval(runTimer); $("go").disabled = false; $("rtitle").textContent = "Done"; $("rbar").firstElementChild.style.width = "100%"; $("rbar").classList.add("ok");
    if (stepUrl) URL.revokeObjectURL(stepUrl);
    stepUrl = URL.createObjectURL(new Blob([m.step], { type: "application/step" }));
    $("dl").href = stepUrl; $("dl").download = (chosen.name.replace(/\.[^.]+$/, "") || "part") + ".step"; $("result").hidden = false;
  } else if (m.t === "error") { clearInterval(runTimer); $("go").disabled = false; $("rtitle").textContent = "Failed"; $("log").textContent += "\n" + m.s; }
}

/* ---------- storage ---------- */
async function storeInfo() {
  try {
    const c = await caches.open(CACHE), ks = await c.keys(); const n = Object.values(sizes()).reduce((s, v) => s + v, 0);
    $("storeinfo").textContent = ks.length + " files, " + mb(n) + " of downloaded data kept in this browser."; $("store").hidden = false;
  } catch (e) { /* no cache */ }
}
$("wipe").onclick = async () => {
  if (!confirm("Remove the downloaded converter from this browser? You can download it again later.")) return;
  await caches.delete(CACHE); localStorage.removeItem(KEY_OK); localStorage.removeItem(KEY_SIZES);
  const regs = await navigator.serviceWorker.getRegistrations(); await Promise.all(regs.map((r) => r.unregister()));
  location.reload();
};
$("again").onclick = () => { localStorage.removeItem(KEY_NO); location.reload(); };
main().catch((e) => { loadUI.show(true); loadUI.title("Something went wrong"); loadUI.error(String(e.message || e)); });
