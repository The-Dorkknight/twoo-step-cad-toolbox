/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   One tool page: drop a file, pick settings (from the plug-in's own manifest), run, see the result in 3D, download.
   The page says which tool it is with <body data-tool="..."> and loads engine.js and viewer.js first. */
"use strict";
(async () => {
  const { $, mb } = Twoo;
  const id = document.body.dataset.tool;
  const t = await Twoo.tool(id);
  document.title = t.title + " · Twoo STEP CAD Toolbox";
  $("ttitle").textContent = t.title; $("tblurb").textContent = t.blurb;
  $("file").accept = t.accept; $("dzaccept").textContent = t.accept.split(",").join(" ");
  await Twoo.tabs(id);
  Twoo.batteryHint($("battery"));
  Twoo.storeInfo($("storeinfo")); $("wipe").onclick = Twoo.wipe;

  let eng = null, chosen = null, desc = null, stepUrl = null, timer = null, viewer = null, previews = {};
  const times = { start: null };
  const onRun = (m) => {
    if (m.t === "log") { const l = $("log"); l.textContent += m.s + "\n"; l.scrollTop = l.scrollHeight; }
    else if (m.t === "prog") $("rbar").firstElementChild.style.width = Math.max(2, Math.min(100, 100 * m.f)) + "%";
    else if (m.t === "done") done(m);
    else if (m.t === "error") { clearInterval(timer); $("go").disabled = false; $("rtitle").textContent = "Failed"; $("log").textContent += "\n" + m.s; }
  };
  eng = await Twoo.prepare(t, onRun);
  if (!eng) return;
  times.start = eng.startSeconds;
  desc = eng.ready.describe;
  $("tool").hidden = false;
  Twoo.storeInfo($("storeinfo"));
  $("speedups").textContent = (eng.ready.loaded && eng.ready.loaded.length) ? "Speed-ups loaded: " + eng.ready.loaded.join(", ") : "";
  buildOptions(desc);

  /* settings: mesh2step gets its preset buttons (Draft first in the browser), every tool gets its manifest's settings */
  function field(q) {
    const id = "o-" + q.name, help = (q.help || "").replace(/"/g, "&quot;");
    if (q.type === "bool") return '<label class="cb" title="' + help + '"><input type="checkbox" id="' + id + '"' + (q.default ? " checked" : "") + "> " + q.name.replace(/_/g, " ") + "</label>";
    if (q.type === "choice") return '<label title="' + help + '">' + q.name.replace(/_/g, " ") + ' <select id="' + id + '">' + q.choices.map((c) => "<option" + (String(c) === String(q.default) ? " selected" : "") + ">" + c + "</option>").join("") + "</select></label>";
    const typ = q.type === "str" ? "text" : "number", step = q.type === "int" ? "1" : "any";
    return '<label title="' + help + '">' + q.name.replace(/_/g, " ") + ' <input type="' + typ + '" step="' + step + '" id="' + id + '" value="' + (q.default == null ? "" : q.default) + '"></label>';
  }
  function buildOptions(d) {
    const basic = d.params.filter((q) => !q.advanced), adv = d.params.filter((q) => q.advanced);
    $("opts").innerHTML = basic.map(field).join("");
    $("optsadv").innerHTML = adv.map(field).join("");
    $("advwrap").hidden = !adv.length;
    if (d.presets) {
      const box = $("presets"); box.hidden = false;
      box.innerHTML = d.presets.map((p, i) => '<label title="' + p.line.replace(/"/g, "&quot;") + '"><input type="radio" name="pr" value="' + p.id + '"' + (p.id === "draft" ? " checked" : "") + "><b>" + p.name + '</b><small class="mut">' + p.tag + (p.id === "draft" ? " · best in a browser" : "") + "</small></label>").join("");
      const apply = () => { const p = d.presets.find((x) => x.id === box.querySelector("input:checked").value); for (const [k, v] of Object.entries(p.settings)) { const el = $("o-" + k); if (!el) continue; if (el.type === "checkbox") el.checked = !!v; else el.value = v; } };
      box.onchange = apply; apply();
      $("optswrap").open = false;
    }
  }
  function values() {
    const out = {};
    for (const q of desc.params) { const el = $("o-" + q.name); if (!el) continue; out[q.name] = el.type === "checkbox" ? el.checked : el.value; }
    return out;
  }

  function pick(f) {
    if (!f) return;
    if (id === "scad2step" && /\.scad$/i.test(f.name)) { $("fileinfo").textContent = "A .scad file needs the OpenSCAD program, which a browser does not have. In OpenSCAD use File → Export → Export as CSG, then drop the .csg here."; return; }
    chosen = f; $("fileinfo").textContent = f.name + " · " + mb(f.size); $("go").disabled = false;
    if (f.size > 60 * 1048576) $("fileinfo").textContent += " — large for a browser tab; the desktop version copes better";
  }
  $("dz").onclick = () => $("file").click();
  $("file").onchange = (e) => pick(e.target.files[0]);
  $("dz").ondragover = (e) => { e.preventDefault(); $("dz").classList.add("on"); };
  $("dz").ondragleave = () => $("dz").classList.remove("on");
  $("dz").ondrop = (e) => { e.preventDefault(); $("dz").classList.remove("on"); pick(e.dataTransfer.files[0]); };

  let t0 = 0;
  $("go").onclick = async () => {
    if (!chosen) return;
    $("go").disabled = true; $("runcard").hidden = false; $("result").hidden = true; $("log").textContent = ""; $("viewwrap").hidden = true;
    $("rtitle").textContent = "Working…"; $("rbar").firstElementChild.style.width = "2%"; $("rbar").classList.remove("ok");
    t0 = performance.now(); clearInterval(timer);
    timer = setInterval(() => { $("relapsed").textContent = Math.round((performance.now() - t0) / 1000) + " s"; }, 500);      // the life sign
    const v = values(), scale = { mm: 1, inches: 25.4, cm: 10, m: 1000 }[v.units] || 1;
    eng.worker.postMessage({ t: "run", pid: id, name: chosen.name, buf: await chosen.arrayBuffer(), params: JSON.stringify(v),
                             preview: desc.preview, meshPreview: desc.mesh_preview && /\.(stl|obj|ply|3mf|off)$/i.test(chosen.name), scale });
  };

  function done(m) {
    clearInterval(timer); $("go").disabled = false;
    const wall = (performance.now() - t0) / 1000;
    $("rtitle").textContent = m.result.ok ? "Done" : "Finished with problems (see the log)";
    $("rbar").firstElementChild.style.width = "100%"; $("rbar").classList.toggle("ok", m.result.ok);
    if (m.result.summary) $("log").textContent += "\n" + m.result.summary + "\n";
    if (m.step) {
      if (stepUrl) URL.revokeObjectURL(stepUrl);
      stepUrl = URL.createObjectURL(new Blob([m.step], { type: "application/step" }));
      const stem = chosen.name.replace(/\.[^.]+$/, "") || "part";
      $("dl").href = stepUrl; $("dl").download = desc.output.replace("{stem}", stem); $("result").hidden = false;
    }
    $("times").innerHTML = "<tr><th>Where the time went</th><th class=num>seconds</th></tr>" +
      [["Starting the engine (once per page)", times.start], ["The job itself", m.times.job], ["Making the 3D preview", m.times.preview], ["Everything, as you waited", wall]]
        .map(([k, s]) => "<tr><td>" + k + "</td><td class=num>" + (s == null ? "–" : s.toFixed(1)) + "</td></tr>").join("");
    previews = { result: m.preview, mesh: m.meshPreview };
    if (m.preview) {
      $("viewwrap").hidden = false;
      if (!viewer) viewer = TwooViewer($("gl"));
      $("vmesh").hidden = !m.meshPreview;
      show("result");
    }
  }
  function show(which) {
    const d = previews[which]; if (!d || !viewer) return;
    $("vres").classList.toggle("on", which === "result"); $("vmesh").classList.toggle("on", which === "mesh");
    requestAnimationFrame(() => {
      viewer.load(d);
      const c = d.counts;
      $("vinfo").textContent = which === "result" ? (c ? c.plane + " flat · " + c.round + " round · " + c.nurbs + " smooth (NURBS) · " + c.facet + " facet triangles" : d.tris + " triangles") : "original mesh · " + d.tris + " triangles";
    });
  }
  $("vres").onclick = () => show("result");
  $("vmesh").onclick = () => show("mesh");
})().catch((e) => { const el = document.getElementById("lerr"); document.getElementById("loading").hidden = false; el.hidden = false; el.textContent = String(e.message || e); });
