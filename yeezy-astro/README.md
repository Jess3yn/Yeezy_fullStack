
## P3-4 Pantallas e idiomas

- Meta viewport con `width=device-width, initial-scale=1, viewport-fit=cover` en `Layout.astro`.
- CSS mobile-first: los estilos base son para telefono y se agregan reglas con `min-width` en 360, 768 y 1200 px. La rejilla de productos pasa de 2 a 3 y a 6 columnas. No hay scroll horizontal.
- Orientacion: se usa `100dvh` en el cuerpo y en el reproductor, y en horizontal con poca altura el menu deja de ser fijo.
- Safe areas: el cuerpo, el menu fijo, el pie y los avisos usan `env(safe-area-inset-*)`.
- i18n de Astro en `astro.config.mjs`: `defaultLocale: 'es'`, `locales: ['es', 'en']` y `prefixDefaultLocale: false`. Las paginas en ingles estan en `src/pages/en/` y se abren con `/en/...`.
- Los textos estan en `src/i18n/ui.js` (es y en) y los componentes reciben la prop `lang`.
- `lang` en `<html>`, links `hreflang` (es, en y x-default) y selector ES / EN arriba de cada pagina que lleva a la misma pagina en el otro idioma.
- No se traducen los nombres de productos, que vienen del backend, ni el panel `/admin`.
- Como probar: `npm run build`, `npm run preview`, abrir la PWA instalada y cambiar entre ES y EN.