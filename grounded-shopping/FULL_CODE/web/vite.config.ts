/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server proxies /api to the FastAPI backend (FULL_CODE/serve_api.py).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": process.env.R3_API_URL ?? "http://127.0.0.1:8000" },
  },
  test: { environment: "jsdom" },
});
