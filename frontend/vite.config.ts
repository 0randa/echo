import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  // Keep the backend address server-side. Only VITE_API_URL is public.
  const { BACKEND_URL } = loadEnv(mode, process.cwd(), "BACKEND_URL");
  const proxy = {
    "/api/v1": {
      target: BACKEND_URL || "http://localhost:8000",
      changeOrigin: true,
    },
  };

  return {
    plugins: [react()],
    resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
    server: { port: 3000, strictPort: true, proxy },
    preview: { port: 3000, strictPort: true, proxy },
  };
});
