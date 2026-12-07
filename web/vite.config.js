import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  build: { rollupOptions: { input: { studio: "index.html", travel: "travel.html" } } },
  plugins: [tailwindcss()],
  esbuild: { jsx: "automatic" },
  server: { proxy: { '/api': 'http://127.0.0.1:8008' } },
});
