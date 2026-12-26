import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En développement, l'API tourne à part (python -m sunshare.api.server) : on lui relaie /api et /ws.
// « --mode offline » : le même code en un seul fichier, 3D comprise, pour la page hors ligne (tools/make_replay.py).
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: "./",
  server: {
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
  build: mode === "offline"
    ? { outDir: "dist/offline", chunkSizeWarningLimit: 2000, rolldownOptions: { output: { codeSplitting: false } } }
    : { chunkSizeWarningLimit: 1000 },
}));
