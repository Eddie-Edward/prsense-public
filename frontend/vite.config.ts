import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// During dev, proxy /api to the FastAPI backend so the frontend can use
// relative URLs and avoid CORS. Override the target with VITE_API_PROXY.
const apiProxyTarget = process.env.VITE_API_PROXY ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 4173,
  },
});


