import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// El dev server proxya /api al backend FastAPI (puerto 8000), así el frontend
// usa rutas relativas y no hay líos de CORS en desarrollo.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
