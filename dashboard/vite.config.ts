import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the Vite server proxies /api to the FastAPI agent, exactly
// like nginx does in the container, so the app is always same-origin.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "localhost",
    port: 8501,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
