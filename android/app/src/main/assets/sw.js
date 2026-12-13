/* Empire Control service worker.
   Never caches /api or the dashboard HTML: only the install icons and the manifest.
   Everything else goes to the network, so a stale page can never look live. */
const CACHE = 'empire-static-v1';
const STATIC = ['/manifest.webmanifest', '/icons/icon-192.png', '/icons/icon-512.png', '/icons/icon-maskable-512.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(STATIC)).then(() => self.skipWaiting()).catch(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  if (u.pathname.startsWith('/api/')) return;
  if (STATIC.indexOf(u.pathname) < 0) return;
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
