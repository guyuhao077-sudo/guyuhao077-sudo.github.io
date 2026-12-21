/* Offline-First Service Worker · GU YUHAO Quant Lab (v9-5a6c7824) */
const CACHE_NAME = 'quant-lab-v9-5a6c7824';
const CORE_SHELL = [
  "./",
  "./index.html",
  "./404.html",
  "./favicon.svg",
  "./icon-180.png",
  "./icon-192.png",
  "./icon-512.png",
  "./manifest.webmanifest",
  "./design-system/studio_theme.css",
  "./design-system/qs_nav_shell.js"
];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.addAll(CORE_SHELL);
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.filter(function (k) { return k !== CACHE_NAME; }).map(function (k) { return caches.delete(k); })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener('message', function (event) {
  const data = event.data || {};
  if (data.type !== 'PRECACHE_CORE' || !Array.isArray(data.urls)) return;
  const replyPort = event.ports && event.ports[0];
  event.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      let cached = 0;
      return Promise.all(
        data.urls.map(function (u) {
          return fetch(u, { cache: 'no-cache' }).then(function (res) {
            if (res && res.ok) {
              cached++;
              return cache.put(u, res.clone());
            }
          }).catch(function () {});
        })
      ).then(function () {
        if (replyPort) replyPort.postMessage({ ok: true, cached: cached, total: data.urls.length });
      });
    })
  );
});

self.addEventListener('fetch', function (event) {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.headers.get('range') || url.pathname.endsWith('.mp4')) return;

  const isHtml = req.mode === 'navigate' || url.pathname.endsWith('.html') || url.pathname.endsWith('/');
  if (isHtml) {
    event.respondWith(
      fetch(req).then(function (res) {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then(function (c) { c.put(req, copy); });
        }
        return res;
      }).catch(function () {
        return caches.match(req).then(function (hit) {
          return hit || caches.match('./index.html');
        });
      })
    );
    return;
  }

  event.respondWith(
    caches.match(req).then(function (cached) {
      const networkFetch = fetch(req).then(function (res) {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then(function (c) { c.put(req, copy); });
        }
        return res;
      }).catch(function () { return cached; });
      return cached || networkFetch;
    })
  );
});
