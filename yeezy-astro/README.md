## P3-3 Offline real

El service worker esta en `public/sw.js` y `astro.config.mjs` usa `injectManifest` para pasarle la lista de archivos del build.

- Install: guarda en cache el shell (HTML, CSS, JS, iconos) y `offline.html`, y llama a `skipWaiting()`.
- Activate: borra los caches de versiones viejas y llama a `clients.claim()`.
- Fetch:
  - Paginas: red primero; sin red usa la copia guardada y si no existe muestra `offline.html`.
  - CSS, JS, imagenes y fuentes: cache primero.
  - Consultas GraphQL del catalogo: red primero, se guarda la respuesta.
- Layout.astro muestra un aviso cuando el navegador esta sin conexion.
- Para actualizar el cache se cambia `VERSION` en `sw.js`.

Como probar: `npm run build`, `npm run preview`, abrir la tienda, recargar una vez, F12 > Network > Offline y navegar.