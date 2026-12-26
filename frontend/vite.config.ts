import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
const target = "http://127.0.0.1:8312";
export default defineConfig({
  plugins: [vue()],
  build: { emptyOutDir: false },
  server: {
    proxy: {
      "/api": target,
      "/results.json": target,
      "/v3": target,
      "/docs": target,
      "/openapi.json": target,
      "/client.js": target,
      "/desk.js": target,
    },
  },
});
