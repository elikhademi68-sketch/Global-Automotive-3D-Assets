// Service Worker for the OBD-II AI Diagnostics PWA.
// It caches the app shell and generic reference JSON so the interface opens
// offline. It NEVER claims offline live vehicle diagnostics: ECU data and online
// AI/retrieval still require the adapter and network. No API key or vehicle data
// is stored by this worker.

const CACHE_VERSION = 'obd-ai-shell-v4';
const SHELL = [
  './',
  './index.html',
  './styles.css',
  './theme-init.js',
  './main.mjs',
  './ui.mjs',
  './manifest.webmanifest',
  './vendor/qrcode.js',
  './core/analysis.mjs',
  './core/datasets.mjs',
  './core/elm327.mjs',
  './core/obd2.mjs',
  './core/online.mjs',
  './core/pids.mjs',
  './core/pwa.mjs',
  './core/preferences.mjs',
  './core/report.mjs',
  './core/session.mjs',
  './core/transports.mjs',
  './core/uds.mjs',
  './icons/icon.svg',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png',
];

function absUrl(path) {
  return new URL(path, self.registration.scope).href;
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_VERSION);
    // Cache each shell file independently. A missing optional icon must not stop
    // the app shell from being installed, but a missing core module is reported
    // to the page by CACHE_STATUS instead of inventing a cached response.
    await Promise.allSettled(SHELL.map((path) => cache.add(new Request(absUrl(path), { cache: 'reload' }))));
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((name) => name !== CACHE_VERSION).map((name) => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'SKIP_WAITING') {
    self.skipWaiting();
    return;
  }
  if (data.type === 'CACHE_STATUS') {
    const port = event.ports && event.ports[0];
    (async () => {
      const cache = await caches.open(CACHE_VERSION);
      const keys = await cache.keys();
      const result = {
        type: 'cache-status',
        version: CACHE_VERSION,
        scope: self.registration.scope,
        shellEntries: keys.length,
        cachedPaths: keys.map((request) => {
          try { return new URL(request.url).pathname; } catch (err) { return request.url; }
        }),
        cachedAt: new Date().toISOString(),
        note: 'Cached app shell and generic reference JSON only. Cached interface is not live vehicle data.',
      };
      if (port) port.postMessage(result);
    })().catch(() => {
      if (port) port.postMessage({ type: 'cache-status', version: CACHE_VERSION, shellEntries: 0, error: 'Could not read the cache status.' });
    });
    return;
  }
  if (data.type === 'CLEAR_APP_CACHE') {
    const port = event.ports && event.ports[0];
    (async () => {
      await caches.delete(CACHE_VERSION);
      if (port) port.postMessage({ type: 'cache-cleared', version: CACHE_VERSION, clearedAt: new Date().toISOString() });
    })().catch(() => { if (port) port.postMessage({ type: 'cache-cleared', error: 'Could not clear the app cache.' }); });
  }
});

function isCacheableStatic(pathname) {
  return /\.(?:mjs|js|css|svg|png|ico|webmanifest)$/i.test(pathname) || pathname.endsWith('/');
}

async function withCacheMarker(response, source) {
  try {
    const headers = new Headers(response.headers);
    headers.set('X-OBD-Cache', source);
    return new Response(await response.arrayBuffer(), { status: response.status, statusText: response.statusText, headers });
  } catch (err) {
    return response;
  }
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // The API is live-only: do not cache AI results, provider health or VIN
  // decodes. When the network is offline the fetch fails honestly and the UI
  // shows its offline state.
  if (url.pathname.startsWith('/api/')) return;
  if (url.pathname === '/ws/health') return;

  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response && response.ok) {
          const cache = await caches.open(CACHE_VERSION);
          cache.put(absUrl('./index.html'), response.clone()).catch(() => {});
          return withCacheMarker(response, 'network');
        }
        return response;
      } catch (err) {
        const cache = await caches.open(CACHE_VERSION);
        const cached = (await cache.match(absUrl('./index.html'))) || (await cache.match(absUrl('./')));
        if (cached) return withCacheMarker(cached, 'offline-cache');
        return new Response('The app shell is not cached yet. Reconnect once, then try offline again.', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
      }
    })());
    return;
  }

  if (url.pathname.endsWith('.json')) {
    // Generic reference JSON: network first, cached copy as an explicitly
    // marked fallback. This is reference data, not a live vehicle reading.
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response && response.ok) {
          const cache = await caches.open(CACHE_VERSION);
          cache.put(request, response.clone()).catch(() => {});
          return withCacheMarker(response, 'network');
        }
        return response;
      } catch (err) {
        const cached = await caches.match(request);
        if (cached) return withCacheMarker(cached, 'offline-cache');
        throw err;
      }
    })());
    return;
  }

  if (!isCacheableStatic(url.pathname)) return;
  event.respondWith((async () => {
    const cached = await caches.match(request);
    if (cached) return withCacheMarker(cached, 'cache');
    try {
      const response = await fetch(request);
      if (response && response.ok) {
        const cache = await caches.open(CACHE_VERSION);
        cache.put(request, response.clone()).catch(() => {});
      }
      return response;
    } catch (err) {
      return new Response('', { status: 503, statusText: 'Offline and not cached' });
    }
  })());
});
