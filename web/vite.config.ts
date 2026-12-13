import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// During development the API runs on port 8080 (uvicorn); Vite proxies /api to it.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Old iPhones/iPads (iOS 15) use the web app: let the CSS minifier rewrite range media
  // queries (`width >= 64rem`) and other new syntax into forms Safari 15 understands.
  build: { cssTarget: ["safari15"] },
  server: {
    host: true,
    port: 5173,
    proxy: { "/api": "http://localhost:8080" },
  },
});
