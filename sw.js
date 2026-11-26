// Service Worker der Gelber-Sack-App: hält die App offline bereit und zeigt die Push-Erinnerungen an.
const CACHE = 'gelber-sack-v1';
const DATEIEN = ['./', 'index.html', 'manifest.webmanifest', 'termine.json', 'bild.png',
                 'icon-180.png', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(DATEIEN)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(namen => Promise.all(namen.filter(n => n !== CACHE).map(n => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

// Erst aus dem Netz holen (damit neue Termine ankommen), ohne Netz aus dem Speicher.
self.addEventListener('fetch', event => {
  const anfrage = event.request;
  if (anfrage.method !== 'GET' || new URL(anfrage.url).origin !== self.location.origin) return;
  event.respondWith(
    fetch(anfrage)
      .then(antwort => {
        if (antwort.ok) {
          const kopie = antwort.clone();
          caches.open(CACHE).then(c => c.put(anfrage, kopie));
        }
        return antwort;
      })
      .catch(() => caches.match(anfrage, { ignoreSearch: true }))
  );
});

self.addEventListener('push', event => {
  let daten = {};
  try { daten = event.data ? event.data.json() : {}; } catch (e) { daten = { text: event.data && event.data.text() }; }
  const titel = daten.titel || '🟡 Gelbe Säcke runterbringen!';
  const optionen = {
    body: daten.text || 'Morgen früh wird der gelbe Sack abgeholt.',
    icon: 'icon-192.png',
    badge: 'icon-192.png',
    image: 'bild.png',
    tag: 'gelber-sack',
    renotify: true,
    requireInteraction: true,
    data: { url: './?alarm=1' }
  };
  const arbeit = [self.registration.showNotification(titel, optionen)];
  if (self.navigator && 'setAppBadge' in self.navigator) {
    arbeit.push(self.navigator.setAppBadge(1).catch(() => {}));
  }
  event.waitUntil(Promise.all(arbeit));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const ziel = new URL((event.notification.data && event.notification.data.url) || './?alarm=1', self.location.href).href;
  event.waitUntil((async () => {
    const fenster = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const f of fenster) {
      if ('focus' in f) {
        f.postMessage('alarm');
        return f.focus();
      }
    }
    return self.clients.openWindow(ziel);
  })());
});
