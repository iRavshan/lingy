// Remu Service Worker v3
// Pages, CSS, JS and pictures always come from the network first, so a new version shows
// on a normal reload; the cache is only a fallback for offline use. Big media (videos,
// sounds, models) and hashed files (whose URL changes with their content) stay cache-first.
const CACHE_NAME = 'remu-v17';
const OFFLINE_URL = '/';

const PRECACHE_ASSETS = [
  '/',
  '/static/img/logo.png',
  '/static/img/favicon/android-chrome-192x192.png',
  '/static/img/favicon/android-chrome-512x512.png',
];

// learn.3f2a9c1b7e4d.css: collectstatic puts a 12-character content hash in the name
const HASHED = /\.[0-9a-f]{12}\.[a-z0-9]+$/i;
const HEAVY = /\.(mp4|webm|mov|mp3|wav|ogg|m4a|task|tflite|bin|onnx|wasm|data)$/i;

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_ASSETS)));
  self.skipWaiting();
});

// Drop every older cache, including the CSS/JS kept by earlier versions
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((n) => n !== CACHE_NAME).map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

function store(request, response) {
  if (response.ok && response.status === 200 && !response.redirected) {
    const clone = response.clone();
    caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
  }
  return response;
}

function networkFirst(request, fallback) {
  return fetch(request)
    .then((response) => store(request, response))
    .catch(() => caches.match(request).then((cached) => cached || (fallback && caches.match(fallback))));
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  if (!request.url.startsWith(self.location.origin)) return;  // CDN fonts and icons

  const url = new URL(request.url);
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin/')) return;

  if (url.pathname.startsWith('/static/')) {
    if (request.headers.has('range')) return;  // video seeking goes straight to the network
    if (HASHED.test(url.pathname) || HEAVY.test(url.pathname)) {
      event.respondWith(caches.match(request).then((cached) => cached || fetch(request).then((r) => store(request, r))));
    } else {
      event.respondWith(networkFirst(request));
    }
    return;
  }

  // HTML pages; the signed-in area is never stored
  if (request.headers.get('Accept')?.includes('text/html')) {
    if (url.pathname.startsWith('/user/')) return;
    event.respondWith(networkFirst(request, OFFLINE_URL));
  }
});
