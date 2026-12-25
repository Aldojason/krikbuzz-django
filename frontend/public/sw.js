// Offline shell. The scorecard itself is restored by the app from the copy it keeps on the device.
const CACHE = 'kb-react-v2';

self.addEventListener('install', (e) => e.waitUntil((async () => {
  const cache = await caches.open(CACHE);
  const html = await (await fetch('/')).text();
  // The build gives files hashed names, so read them out of the page instead of listing them by hand.
  const assets = [...html.matchAll(/(?:src|href)="(\/[^"]+)"/g)].map((m) => m[1]);
  await cache.addAll([...new Set(['/', ...assets])]);
  await self.skipWaiting();
})()));
self.addEventListener('activate', (e) => e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
  e.respondWith(fetch(e.request).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(url.pathname, copy)); }
    return res;
  }).catch(async () => (await caches.match(url.pathname)) || caches.match('/')));
});

self.addEventListener('push', (e) => {
  const data = e.data?.json() || {};
  e.waitUntil(self.registration.showNotification(data.title || 'Wicket!', { body: data.body, icon: '/icons/icon-192.png', tag: `wicket-${data.matchId}`, renotify: true, data }));
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.openWindow(`/?match=${encodeURIComponent(e.notification.data?.matchId || 'demo')}`));
});
