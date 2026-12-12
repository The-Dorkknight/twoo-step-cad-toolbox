/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   Service worker for every page under app/: answers a request from the downloaded-data cache when it is there, so the
   engine starts without the network after the first download. Everything else goes to the network as usual. */
const CACHE = "twoo-step-web-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  e.respondWith(caches.open(CACHE).then((c) => c.match(r.url)).then((hit) => hit || fetch(r)));
});
