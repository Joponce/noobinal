// Si la app se abre y Noobinal está apagado, muestra apagado.html en vez del error del navegador. No guarda nada más: los datos y las pantallas siempre se piden de nuevo.
const COPIA = "hud-apagado-2";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(COPIA).then(c => c.add("/apagado.html"))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(l => Promise.all(l.filter(k => k !== COPIA).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => { if (e.request.mode === "navigate") e.respondWith(fetch(e.request).catch(() => caches.match("/apagado.html"))); });
