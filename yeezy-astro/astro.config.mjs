// @ts-check
import { defineConfig } from 'astro/config';

import react from '@astrojs/react';
import { AstroPWAIntegration as AstroPWA } from '@vite-pwa/astro';

// https://astro.build/config
export default defineConfig({
  site: 'https://yeezy-store.netlify.app',
  i18n: {
    defaultLocale: 'es',
    locales: ['es', 'en'],
    routing: {
      prefixDefaultLocale: false
    }
  },
  integrations: [
    react(),
    AstroPWA({
      registerType: 'autoUpdate',
      strategies: 'injectManifest',
      filename: 'sw.js',
      injectManifest: {
        swSrc: 'public/sw.js',
        globPatterns: ['**/*.{js,css,html,png,svg,ico,webmanifest}']
      },
      manifest: {
        name: 'YZY',
        short_name: 'YZY',
        description: 'Tienda oficial YZY',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        theme_color: '#111111',
        background_color: '#ffffff',
        lang: 'es',
        orientation: 'any',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' }
        ]
      }
    })
  ]
});