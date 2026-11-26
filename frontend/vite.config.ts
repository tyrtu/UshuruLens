import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Listen on both IPv4 and IPv6 (dual-stack) so http://localhost:5173 and
    // http://127.0.0.1:5173 both work regardless of how the OS resolves "localhost".
    host: "::",
    proxy: {
      // 127.0.0.1 (not "localhost") so the target matches uvicorn's bind address
      // exactly and never depends on IPv4/IPv6 resolution of "localhost".
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/health": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: false,
    // Unit/component tests live under src; browser tests under e2e/ run via Playwright.
    include: ["src/**/*.test.{ts,tsx}"],
    exclude: ["e2e/**", "node_modules/**", "dist/**"],
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          react: ["react", "react-dom", "react-router-dom"],
          query: ["@tanstack/react-query"],
          charts: ["recharts"],
        },
      },
    },
  },
});
