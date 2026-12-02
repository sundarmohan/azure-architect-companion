import { defineConfig } from "vitest/config";

export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 5178,
    strictPort: true,
    proxy: {
      "/api/v3": "http://127.0.0.1:18083",
      "/health/ready": "http://127.0.0.1:18083",
    },
  },
  test: { environment: "jsdom" },
});
