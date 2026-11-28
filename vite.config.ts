import { defineConfig } from "vite";

export default defineConfig({
  root: "frontend",
  build: { outDir: "../public", emptyOutDir: true, sourcemap: false },
  server: {
    host: "127.0.0.1",
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
