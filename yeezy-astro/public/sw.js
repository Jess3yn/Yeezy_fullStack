const VERSION = 'v3';
const CACHE_SHELL = 'yzy-shell-' + VERSION;
const CACHE_ASSETS = 'yzy-assets-' + VERSION;
const CACHE_DATOS = 'yzy-datos-' + VERSION;
const CACHES_ACTUALES = [CACHE_SHELL, CACHE_ASSETS, CACHE_DATOS];

const precache = self.__WB_MANIFEST.map((e) => new URL(e.url, self.location.origin).pathname);
const shell = [...new Set([...precache, '/', '/offline.html'])];

self.addEventListener('install', (event) => {
  console.log('SW: install');
  event.waitUntil(
    caches.open(CACHE_SHELL).then((cache) => cache.addAll(shell)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  console.log('SW: activate');
  event.waitUntil(
    caches.keys()
      .then((nombres) => Promise.all(
        nombres.filter((n) => !CACHES_ACTUALES.includes(n)).map((n) => caches.delete(n))
      ))
      .then(() => self.clients.claim())
  );
});

async function hash(texto) {
  const datos = new TextEncoder().encode(texto);
  const buf = await crypto.subtle.digest('SHA-1', datos);
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function redPrimeroGraphql(request) {
  const cuerpo = await request.clone().text();
  const clave = new Request(self.location.origin + '/__graphql/' + (await hash(cuerpo)));
  const cache = await caches.open(CACHE_DATOS);
  try {
    const respuesta = await fetch(request);
    if (respuesta.ok) {
      const datos = await respuesta.clone().json();
      if (!datos.errors) {
        cache.put(clave, respuesta.clone());
      }
    }
    return respuesta;
  } catch {
    const guardada = await cache.match(clave);
    if (guardada) {
      return guardada;
    }
    return new Response(
      JSON.stringify({ errors: [{ message: 'Sin conexion y sin datos guardados' }] }),
      { status: 503, headers: { 'Content-Type': 'application/json' } }
    );
  }
}

async function redPrimeroPagina(request) {
  const cache = await caches.open(CACHE_SHELL);
  try {
    const respuesta = await fetch(request);
    if (respuesta.ok) {
      cache.put(request, respuesta.clone());
    }
    return respuesta;
  } catch {
    const sinBarra = new URL(request.url).pathname.replace(/\/$/, '') || '/';
    const guardada = (await cache.match(request, { ignoreSearch: true })) || (await cache.match(sinBarra));
    return guardada || cache.match('/offline.html');
  }
}

async function cachePrimero(request) {
  const cache = await caches.open(CACHE_ASSETS);
  const guardada = (await caches.match(request)) || (await cache.match(request));
  if (guardada) {
    return guardada;
  }
  const respuesta = await fetch(request);
  if (respuesta.ok) {
    cache.put(request, respuesta.clone());
  }
  return respuesta;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method === 'POST' && url.pathname.includes('graphql')) {
    event.respondWith(redPrimeroGraphql(request));
    return;
  }
  if (request.method !== 'GET' || url.origin !== self.location.origin) {
    return;
  }
  if (request.mode === 'navigate') {
    event.respondWith(redPrimeroPagina(request));
    return;
  }
  if (['style', 'script', 'image', 'font'].includes(request.destination)) {
    event.respondWith(cachePrimero(request));
  }
});