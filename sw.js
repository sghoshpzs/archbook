/* Archbook: service worker for offline reading.
 *
 * - Pages (HTML): network first, so readers always get the latest version when online;
 *   the copy is saved and served when offline. Unsaved pages fall back to offline.html.
 * - The site's own CSS and JS: network first too, so new pages never get old styles.
 * - Other assets (images, search index, MathJax/mermaid from the CDN):
 *   served from cache, refreshed in the background (stale-while-revalidate).
 * - Never cached: PDFs, claps, comments and anything that is not a GET.
 *
 * BUILD_ID is replaced at build time by hooks/pwa.py, so every deploy gets fresh
 * caches and the old ones are deleted on activation.
 */
var BUILD_ID = "085e109f746d";
var PAGES = "ab-pages-" + BUILD_ID;
var ASSETS = "ab-assets-" + BUILD_ID;
var SCOPE = self.registration.scope;              // e.g. https://host/archbook/
var PRECACHE = ["./", "offline.html", "manifest.webmanifest",
                "assets/pwa/icon-192.png", "stylesheets/extra.css"];
var CDN_HOSTS = ["cdn.jsdelivr.net", "unpkg.com"];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(PAGES).then(function (cache) {
      return cache.addAll(PRECACHE.map(function (p) { return new URL(p, SCOPE).href; }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) {
        return k.indexOf("ab-") === 0 && k !== PAGES && k !== ASSETS;
      }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

function isPage(req) {
  return req.mode === "navigate" || (req.headers.get("accept") || "").indexOf("text/html") >= 0;
}

function freshAsset(req) {
  return fetch(req, { cache: "no-cache" }).then(function (res) {
    if (res.ok) {
      var copy = res.clone();
      caches.open(ASSETS).then(function (c) { c.put(req, copy); });
    }
    return res;
  }).catch(function () { return caches.match(req, { ignoreSearch: true }).then(function (hit) { return hit || Response.error(); }); });
}

function networkFirst(req) {
  return fetch(req).then(function (res) {
    if (res.ok) {
      var copy = res.clone();
      caches.open(PAGES).then(function (c) { c.put(req, copy); });
    }
    return res;
  }).catch(function () {
    return caches.match(req, { ignoreSearch: true }).then(function (hit) {
      return hit || caches.match(new URL("offline.html", SCOPE).href);
    });
  });
}

function staleWhileRevalidate(event) {
  var req = event.request;
  return caches.open(ASSETS).then(function (cache) {
    return cache.match(req).then(function (hit) {
      var fresh = fetch(req).then(function (res) {
        if (res.ok || res.type === "opaque") cache.put(req, res.clone());
        return res;
      });
      if (hit) { event.waitUntil(fresh.catch(function () {})); return hit; }
      return fresh.catch(function () { return caches.match(req); });
    });
  });
}

self.addEventListener("fetch", function (event) {
  var req = event.request;
  if (req.method !== "GET") return;
  var url = new URL(req.url);
  var sameSite = url.href.indexOf(SCOPE) === 0;
  if (!sameSite && CDN_HOSTS.indexOf(url.hostname) < 0) return;   // claps, giscus, etc.
  if (/\.pdf$/i.test(url.pathname)) return;                        // large; download on demand
  if (url.pathname.endsWith("/sw.js")) return;
  if (sameSite && /\.(css|js)$/.test(url.pathname)) { event.respondWith(freshAsset(req)); return; }
  event.respondWith(sameSite && isPage(req) ? networkFirst(req) : staleWhileRevalidate(event));
});
