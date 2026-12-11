import { defineConfig } from "vite";

// Без @vitejs/plugin-react: JSX обрабатывает esbuild (jsx: automatic).
// Это убирает inline-скрипты HMR из HTML, поэтому строгая CSP
// (script-src 'self') работает даже в dev-режиме.
export default defineConfig({
  esbuild: { jsx: "automatic" },
  server: {
    host: "0.0.0.0",
    port: 5174,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true,
      },
    },
  },
});
