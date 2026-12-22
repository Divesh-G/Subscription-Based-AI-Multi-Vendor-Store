import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev server on 5173 (the port allowed by Django CORS).
// /api and /media are proxied to Django so the frontend can use relative URLs.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': 'http://localhost:8000',
      '/media': 'http://localhost:8000',
    },
  },
});
