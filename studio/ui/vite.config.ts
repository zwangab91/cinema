// The studio site's pages, served at /studio/ (on Vercel and by python -m studio.webapp). npm run dev proxies /api to
// the local server (python -m studio.webapp --demo --edit). VITE_DEMO=1 builds the self-contained demo (src/demo.ts).
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';
import { defineConfig } from 'vite';

const demo = !!process.env.VITE_DEMO;

export default defineConfig({
  base: demo ? './' : '/studio/',
  publicDir: false,
  plugins: [react(), tailwindcss()],
  build: {
    outDir: demo ? path.resolve(process.env.DEMO_OUT || 'dist-demo') : path.resolve('dist', 'studio'),
    emptyOutDir: true,
    target: 'es2022',
    sourcemap: false,
  },
  server: { port: 5174, proxy: { '/api': process.env.STUDIO_API || 'http://127.0.0.1:8766' } },
});
