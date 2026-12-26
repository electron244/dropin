import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  // The browser only ever talks to one origin, so the session cookie needs no cross-site rules.
  const target = loadEnv(mode, '.', 'MUSICLY_').MUSICLY_API_URL || 'http://127.0.0.1:8010';
  const proxy = { '/api': { target, changeOrigin: false } };
  return { plugins: [react()], server: { port: 5173, proxy }, preview: { port: 4173, proxy } };
});
