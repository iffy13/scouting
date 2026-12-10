// Scouting HQ app: opens instantly and works offline with the last data it saw.
// The data file stays encrypted in the cache, exactly as it is on the server.
const SHELL = "hq-shell-v13", DATA = "hq-data-v1", FONTS = "hq-fonts-v1";   // bump SHELL when the page changes a lot
const SHELL_FILES = ["dashboard.html", "dashboard.webmanifest", "dash/icon-192.png", "dash/icon-512.png", "dash/apple-180.png", "dash/favicon-64.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => ![SHELL, DATA, FONTS].includes(k)).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// Network first, but on a slow connection (Glo data) show the saved copy after `wait` ms instead of hanging.
// The download keeps going in the background and replaces the saved copy when it finishes, so the NEXT open is current
// (before, a slow connection never refreshed the saved copy and the app could stay on an old version for good).
async function networkFirst(req, cacheName, key, wait) {
  const cache = await caches.open(cacheName), k = key || req;
  const hit = await cache.match(k, { ignoreSearch: true });
  const net = fetch(req, { cache: "no-store" }).then(res => { if (res.ok) cache.put(k, res.clone()); return res; });
  if (!hit) return net;
  net.catch(() => {});
  if (!wait) return net.catch(() => hit);
  const slow = new Promise(ok => setTimeout(() => ok(hit), wait));
  return Promise.race([net.catch(() => hit), slow]);
}

self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET") return;                                   // GitHub controls go straight to GitHub
  if (url.origin === location.origin) {
    if (url.searchParams.has("fresh")) return;                         // ?fresh=1 always goes to the network
    if (req.mode === "navigate" || url.pathname.endsWith("/dashboard.html"))
      return e.respondWith(networkFirst(req, SHELL, new URL("dashboard.html", self.registration.scope.replace(/dashboard$/, "")).href, 6000));
    if (url.pathname.endsWith("/dashboard/stats.enc.json"))
      return e.respondWith(networkFirst(req, DATA, url.origin + url.pathname));
    if (SHELL_FILES.some(f => url.pathname.endsWith("/" + f)))
      return e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req)));
    return;
  }
  if (url.hostname === "fonts.googleapis.com" || url.hostname === "fonts.gstatic.com") {
    e.respondWith(caches.open(FONTS).then(async c => {
      const hit = await c.match(req);
      const fresh = fetch(req).then(res => { if (res.ok) c.put(req, res.clone()); return res; }).catch(() => hit);
      return hit || fresh;
    }));
  }
});
