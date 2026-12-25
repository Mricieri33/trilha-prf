// Service worker mínimo: deixa o app instalável e abre a tela mesmo se o servidor estiver desligado.
// Dados (API) e downloads sempre vêm do servidor; só a "casca" (HTML, CSS, JS, ícones) fica guardada.
const CACHE = "trilha-prf-v2";
const CASCA = ["/", "/app.js", "/estilo.css", "/icone.svg", "/icone-192.png", "/icone-512.png", "/favicon-32.png", "/manifesto.webmanifest"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CASCA)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith("/api/") || u.pathname.startsWith("/baixar/")) return;
  e.respondWith(fetch(e.request).then((r) => { const cp = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, cp)); return r; }).catch(() => caches.match(e.request)));
});
