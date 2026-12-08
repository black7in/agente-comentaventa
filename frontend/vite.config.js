import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En `npm run dev` Vite reenvía /api al agente (puerto 8002).
// En Docker ese papel lo cumple nginx; ver nginx.conf.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: process.env.AGENTE_URL || "http://localhost:8002", changeOrigin: true, ws: true },
    },
  },
});
