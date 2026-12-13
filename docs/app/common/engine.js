/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   Shared by the hub and every tool page: the tab bar, what a tool downloads, the warning window, the download with its
   progress bar, the engine worker, and the kept-data controls. One cache for all tools, so shared parts download once. */
"use strict";
const Twoo = (() => {
  const APP_VERSION = "0.13.1-wip";
  const CACHE = "twoo-step-web-v1";                         // the same name as in sw.js
  const ROOT = new URL(document.body.dataset.root || "./", location.href).href;
  const MOCK = new URLSearchParams(location.search).get("mock");      // tests: made-up files, a stand-in engine
  const $ = (id) => document.getElementById(id);
  const MB = 1048576;
  const mb = (n) => n >= 1073741824 ? (n / 1073741824).toFixed(1) + " GB" : (n / MB).toFixed(n > 10 * MB ? 0 : 1) + " MB";
  const store = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } };
  const load = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const drop = (k) => { try { localStorage.removeItem(k); } catch (e) { /* private mode */ } };
  const sizes = () => { try { return JSON.parse(load("twoo-web-sizes") || "{}"); } catch (e) { return {}; } };
  let cfg = null;

  async function config() { if (!cfg) cfg = await (await fetch(ROOT + "tools.json")).json(); return cfg; }
  const tool = async (id) => (await config()).tools.find((t) => t.id === id);

  async function cachedJson(url) {
    const c = await caches.open(CACHE);
    let r = await c.match(url);
    if (!r) { r = await fetch(url); if (!r.ok) throw new Error(url.split("/").pop() + " → HTTP " + r.status); await c.put(url, r.clone()); }
    return r.json();
  }

  /* The tab bar: one tab per tool page plus the hub. Each tab is its own page. */
  async function tabs(current) {
    const c = await config(), nav = $("tabs"); if (!nav) return;
    const items = [{ id: "home", page: "", short: "All tools" }].concat(c.tools);
    nav.innerHTML = items.map((t) => '<a href="' + ROOT + t.page + (MOCK ? "?mock=1" : "") + '"' + (t.id === current ? ' class="on" aria-current="page"' : "") + ">" + t.short + "</a>").join("");
  }

  /* What a tool needs, in groups for the warning window: [{label, files:[{url, expect}]}]. */
  async function parts(t) {
    const c = await config();
    if (MOCK) {
      const m = await (await fetch(ROOT + "mock/list.json")).json();
      return m.groups.concat((m.extra || {})[t.id] || []).map((g) => ({ label: g.label, wheel: g.wheel, files: g.files.map((f) => ({ url: new URL(f.url, ROOT).href, expect: f.expect })) }));
    }
    const lock = await cachedJson(c.base + "pyodide-lock.json");
    const seen = new Set(), groups = [];
    groups.push({ label: c.runtime.label, files: c.runtime.files.map((f) => ({ url: c.base + f, expect: 8 * MB })) });
    for (const name of t.packages.concat(["micropip"])) {
      const files = [];
      const add = (n) => {
        n = n.toLowerCase().replace(/_/g, "-"); const p = lock.packages[n];
        if (!p || seen.has(n)) return; seen.add(n); (p.depends || []).forEach(add); files.push({ url: c.base + p.file_name, expect: 4 * MB });
      };
      add(name);
      if (files.length) groups.push({ label: c.labels[name] || name, files });
    }
    for (const w of t.wheels) {
      const d = c.wheels[w]; let url = d.url;
      if (d.pypi) { const j = await cachedJson("https://pypi.org/pypi/" + d.pypi + "/json"); url = j.urls.find((u) => u.packagetype === "bdist_wheel").url; }
      groups.push({ label: d.label, files: [{ url, expect: d.mb * MB }], wheel: true });
    }
    if (t.optional && t.optional.length) {
      let idx = {};
      try { const r = await fetch(ROOT + c.optional.index); if (r.ok) idx = await r.json(); } catch (e) { /* none built yet */ }
      for (const o of t.optional) if (idx[o]) groups.push({ label: c.optional.labels[o] || o, files: [{ url: ROOT + "wheels/" + idx[o], expect: MB }], optional: o });
    }
    groups.push({ label: "The toolbox itself", files: [{ url: ROOT + "tostep.zip?v=" + APP_VERSION, expect: 0.5 * MB }] });   // a new release = a new address, so it is fetched again
    return groups;
  }
  const flat = (groups) => groups.flatMap((g) => g.files);

  async function measure(groups, signal) {
    const c = await caches.open(CACHE), known = sizes();
    await Promise.all(flat(groups).map(async (f) => {
      f.cached = !!(await c.match(f.url));
      if (known[f.url]) { f.size = known[f.url]; return; }
      try { const r = await fetch(f.url, { method: "HEAD", signal }); f.size = +r.headers.get("content-length") || 0; } catch (e) { if (e.name === "AbortError") throw e; }
      if (!f.size) { f.size = f.expect; f.guess = true; }
    }));
    return groups;
  }
  const allCached = async (groups) => { const c = await caches.open(CACHE); for (const f of flat(groups)) if (!(await c.match(f.url))) return false; return true; };

  /* The warning window: what will be installed, how big, what is already here. Resolves true (Yes) or false (No). */
  function ask(t, groups) {
    return new Promise(async (resolve) => {
      const g = $("gate");
      $("gtitle").textContent = "Download " + t.title + "?";
      const rows = $("gdeps"); rows.innerHTML = "<tr><td colspan=3 class=mut>Checking sizes…</td></tr>";
      g.hidden = false;
      $("gyes").onclick = () => { g.hidden = true; resolve(true); };
      $("gno").onclick = () => { g.hidden = true; resolve(false); };
      try {
        await measure(groups);
        let need = 0, have = 0, guess = false;
        rows.innerHTML = groups.map((gr) => {
          const s = gr.files.reduce((a, f) => a + f.size, 0), here = gr.files.every((f) => f.cached);
          if (here) have += s; else need += gr.files.filter((f) => !f.cached).reduce((a, f) => a + f.size, 0);
          guess = guess || gr.files.some((f) => f.guess);
          return "<tr><td>" + gr.label + (gr.optional ? " <small class=mut>(optional)</small>" : "") + "</td><td class=num>" + mb(s) + "</td><td>" + (here ? '<span class="ok">✓ already here</span>' : "to download") + "</td></tr>";
        }).join("");
        $("gtotal").textContent = "To download now: " + mb(need) + (have ? " (" + mb(have) + " already downloaded by another tool)" : "") + (guess ? " · some sizes are estimates" : "");
      } catch (e) { rows.innerHTML = "<tr><td colspan=3 class=mut>Sizes could not be checked (" + (e.message || e) + "). About 200 MB plus the libraries it depends on.</td></tr>"; }
      try { const e = await navigator.storage.estimate(); if (e.quota) { const free = e.quota - e.usage;
        $("gquota").textContent = "This browser has room for about " + mb(free) + "." + (free < 1.1 * 1073741824 ? " That is less than 1 GB, so the download may fail." : ""); } } catch (e) { /* no estimate */ }
    });
  }

  /* The download, with a real progress bar (bytes, speed, time left), three files at a time, each retried. */
  async function download(groups, ui, signal) {
    const c = await caches.open(CACHE), known = sizes(), list = flat(groups);
    await measure(groups, signal);
    const total = list.reduce((s, f) => s + f.size, 0); let done = 0; const t0 = performance.now();
    const bump = (n) => { done += n; ui.progress(done, total, (performance.now() - t0) / 1000); };
    ui.progress(0, total, 0);
    const queue = list.slice();
    async function one(f) {
      if (await c.match(f.url)) { bump(f.size); return; }
      for (let tries = 1; ; tries++) {
        let got = 0;
        try {
          const r = await fetch(f.url, { signal }); if (!r.ok) throw new Error(f.url.split("/").pop() + " → HTTP " + r.status);
          const rd = r.body.getReader(), chunks = [];
          for (;;) { const x = await rd.read(); if (x.done) break; chunks.push(x.value); got += x.value.length; bump(x.value.length); }
          await c.put(f.url, new Response(new Blob(chunks), { headers: { "content-type": r.headers.get("content-type") || "application/octet-stream", "content-length": String(got) } }));
          known[f.url] = got; store("twoo-web-sizes", JSON.stringify(known));
          return;
        } catch (e) {
          done -= got;
          if (e.name === "AbortError" || tries >= 3) throw e;
          await new Promise((r) => setTimeout(r, 800 * tries));
        }
      }
    }
    await Promise.all(Array.from({ length: Math.min(3, queue.length) }, async () => { while (queue.length) await one(queue.shift()); }));
  }

  const loadUI = {
    show(on) { $("loading").hidden = !on; },
    title(t) { $("ltitle").textContent = t; },
    stage(t, pct) { $("lsub").textContent = t; if (pct != null) this.pct(pct); },
    pct(p) { p = Math.max(0, Math.min(100, p)); $("lpct").textContent = Math.floor(p) + "%"; $("lbar").firstElementChild.style.width = p + "%"; },
    progress(done, total, secs) {
      this.pct(total ? 100 * done / total : 0); $("lsub").textContent = mb(done) + " of " + mb(total);
      const rate = secs > 1 ? done / secs : 0;
      $("ltime").textContent = rate ? mb(rate) + "/s, about " + Math.max(1, Math.round((total - done) / rate)) + " s left" : "";
    },
    error(msg) { $("lerr").hidden = !msg; $("lerr").textContent = msg || ""; },
  };

  async function sw() {
    if (!("serviceWorker" in navigator) || !window.caches || !window.Worker) return false;
    await navigator.serviceWorker.register(ROOT + "sw.js", { scope: ROOT }); await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller)
      await new Promise((r) => { navigator.serviceWorker.addEventListener("controllerchange", r, { once: true }); setTimeout(r, 3000); });
    return true;
  }

  /* Everything a tool page does before its tool can be used. Resolves with {worker, ready} or null (declined / failed). */
  async function prepare(t, onMessage) {
    if (!(await sw())) {
      $("declined").hidden = false; $("declined").querySelector("h3").textContent = "This browser can't run the toolbox";
      $("declined").querySelector("p").textContent = "It needs service workers, the cache API and web workers (any current Chrome, Edge, Firefox or Safari). The desktop version works everywhere.";
      $("again").hidden = true; return null;
    }
    let groups = null;
    try { groups = await parts(t); } catch (e) { groups = null; }
    const keyNo = "twoo-web-declined-" + t.id;
    const ready = groups && await allCached(groups);           // everything it needs is here (perhaps fetched by another tool)
    if (!ready) {
      if (load(keyNo) === "1") { $("declined").hidden = false; $("again").onclick = () => { drop(keyNo); location.reload(); }; return null; }
      if (!groups) { loadUI.show(true); loadUI.title("Can't reach the download servers"); loadUI.error("Check the connection and reload the page."); return null; }
      if (!(await ask(t, groups))) { store(keyNo, "1"); $("declined").hidden = false; $("again").onclick = () => { drop(keyNo); location.reload(); }; return null; }
      for (;;) {                                               // download, with Stop / Resume
        loadUI.show(true); loadUI.error(""); loadUI.title("Downloading " + t.title); loadUI.pct(0);
        const ac = new AbortController(); $("lcancel").hidden = false; $("lcancel").textContent = "Stop"; $("lcancel").onclick = () => ac.abort();
        try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { /* optional */ }
        try { await download(groups, loadUI, ac.signal); break; }
        catch (e) {
          loadUI.title(e.name === "AbortError" ? "Stopped" : "The download failed");
          loadUI.error(e.name === "AbortError" ? "What was downloaded is kept; press Resume to carry on." : String(e.message || e) + " — check the connection and press Resume.");
          $("lcancel").textContent = "Resume";
          await new Promise((r) => { $("lcancel").onclick = r; });
        }
      }
    }
    return startEngine(t, groups, onMessage, !!ready);
  }

  function startEngine(t, groups, onMessage, wasCached) {
    loadUI.show(true); loadUI.error(""); loadUI.title(wasCached ? "Starting " + t.title + " from your downloaded copy" : "Starting " + t.title); loadUI.pct(0);
    $("lcancel").hidden = true;
    const t0 = performance.now();
    const beat = setInterval(() => { $("ltime").textContent = "Working… " + Math.round((performance.now() - t0) / 1000) + " s (a slow or battery-saving computer can take a minute or two here)"; }, 1000);
    return new Promise(async (resolve) => {
      /* One engine per browser at a time: each holds about a gigabyte. A second tab (or the page you just left, still closing)
         must wait, or the browser runs out of memory loading OpenCascade ("InternalError: out of memory"). */
      let release = null, haveLock = !navigator.locks;
      for (let n = 0; n < 12 && !haveLock; n++) {
        await new Promise((go) => navigator.locks.request("twoo-engine", { ifAvailable: true }, (lock) => {
          if (!lock) { go(); return null; }
          haveLock = true; go(); return new Promise((r) => { release = r; });
        }));
        if (!haveLock) { loadUI.stage("Waiting for another Twoo page to close", 1); await new Promise((r) => setTimeout(r, 500)); }
      }
      if (!haveLock) {
        clearInterval(beat); loadUI.title("Another Twoo page has the engine open");
        loadUI.error("Each tool engine needs about 1 GB of memory, and one is already running in another tab or window. Close that tab, then reload this page.");
        return resolve(null);
      }
      let up = false;
      const w = new Worker(MOCK ? ROOT + "mock/worker.js" : ROOT + "common/worker.js");
      const stop = () => { try { w.terminate(); } catch (e) { /* gone */ } if (release) release(); };
      addEventListener("pagehide", stop);                         // leaving the page frees the memory at once
      const nice = (s) => /out of memory/i.test(s)
        ? "The browser ran out of memory loading OpenCascade (about 1 GB is needed). Close other tabs and other Twoo pages, then reload this page. " + s
        : s;
      w.onmessage = (e) => {
        const m = e.data;
        if (m.t === "stage") loadUI.stage(m.text, m.pct);
        else if (m.t === "ready") { up = true; clearInterval(beat); loadUI.show(false); resolve({ worker: w, ready: m, startSeconds: (performance.now() - t0) / 1000 }); }
        else if (m.t === "error" && !up) { clearInterval(beat); loadUI.title("The engine did not start"); loadUI.error(nice(m.s)); stop(); resolve(null); }
        else onMessage(m);
      };
      w.onerror = (e) => { clearInterval(beat); loadUI.title("The engine did not start"); loadUI.error(nice(e.message || "worker error")); stop(); resolve(null); };
      const c = cfg, wheels = groups.filter((g) => g.wheel).map((g) => g.files[0].url);
      const optional = groups.filter((g) => g.optional).map((g) => ({ name: g.optional, url: g.files[0].url }));
      w.postMessage({ t: "init", pid: t.id, base: c.base, packages: t.packages, wheels, optional, zip: (flat(groups).find((f) => f.url.includes("tostep.zip")) || { url: ROOT + "tostep.zip" }).url });
    });
  }

  async function storeInfo(el) {
    try {
      const c = await caches.open(CACHE), ks = await c.keys(), known = sizes();
      const n = ks.reduce((s, k) => s + (known[k.url] || 0), 0);
      el.textContent = ks.length ? ks.length + " files, " + mb(n) + " of downloaded data kept in this browser." : "Nothing downloaded yet.";
      return ks.length;
    } catch (e) { return 0; }
  }
  async function wipe() {
    if (!confirm("Remove every downloaded part of the toolbox from this browser? You can download it again later.")) return;
    await caches.delete(CACHE);
    Object.keys(localStorage).filter((k) => k.startsWith("twoo-web-")).forEach(drop);
    const regs = await navigator.serviceWorker.getRegistrations(); await Promise.all(regs.map((r) => r.unregister()));
    location.reload();
  }

  /* A hint when the computer is on battery: battery saving slows WebAssembly a lot (seen: a laptop at 15 % battery). */
  async function batteryHint(el) {
    try {
      if (!navigator.getBattery) return;
      const b = await navigator.getBattery();
      const show = () => { el.hidden = b.charging; el.textContent = "On battery" + (b.level < 0.25 ? " (" + Math.round(b.level * 100) + " %)" : "") + ": plugging in helps a lot. Battery saving can make this several times slower."; };
      show(); b.addEventListener("chargingchange", show); b.addEventListener("levelchange", show);
    } catch (e) { /* not offered by this browser */ }
  }

  return { APP_VERSION, CACHE, ROOT, MOCK, $, mb, config, tool, tabs, parts, measure, allCached, prepare, storeInfo, wipe, batteryHint };
})();
