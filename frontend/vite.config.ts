import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En développement, l'API tourne à part (python -m sunshare.api.server) : on lui relaie /api et /ws.
export default defineConfig({
  plugins: [react()],
  base: "./",
  server: {
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
  build: { chunkSizeWarningLimit: 900 },
});
