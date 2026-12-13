/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   Service worker for every page under app/: answers a request from the downloaded-data cache when it is there, so the
   engine starts without the network after the first download. Everything else goes to the network as usual. */
const CACHE = "twoo-step-web-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
/* Anything the engine fetches that the download list missed (a small dependency of a package, a lock file, a wheel from PyPI) is kept
   the first time it is fetched, so it is never fetched twice. Only the engine's own sources are kept. */
const KEEP = /^https:\/\/(cdn\.jsdelivr\.net\/pyodide\/|yeicor\.github\.io\/|files\.pythonhosted\.org\/|pypi\.org\/pypi\/)/;
self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  e.respondWith(caches.open(CACHE).then(async (c) => {
    const hit = await c.match(r.url);
    if (hit) return hit;
    const res = await fetch(r);
    if (res.ok && res.status === 200 && KEEP.test(r.url)) { try { await c.put(r.url, res.clone()); } catch (err) { /* full: serve it anyway */ } }
    return res;
  }));
});
