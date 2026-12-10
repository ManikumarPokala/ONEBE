/// <reference types="vitest/config" />
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Settings come from the shell, then the repository-root .env (README "Run it locally").
const repoRoot = fileURLToPath(new URL("../..", import.meta.url));

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, repoRoot, "ONEBE_"), ...process.env };
  // The dev server proxies the API so the browser sees one origin: the session cookie stays
  // SameSite=Lax and no CORS credentials are needed (ADR 0008).
  const apiTarget = env.ONEBE_API_PROXY ?? "http://localhost:8000";

  return {
    plugins: [react()],
    server: {
      // Loopback only: dev sign-in must not be reachable from the local network. The container
      // passes --host 0.0.0.0 itself and publishes the port on 127.0.0.1 (docker-compose.yml).
      host: "localhost",
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": apiTarget,
        "/health": apiTarget,
        "/ready": apiTarget,
      },
    },
    preview: {
      port: 4173,
      strictPort: true,
      proxy: {
        "/api": apiTarget,
        "/health": apiTarget,
      },
    },
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test/setup.ts"],
      include: ["src/**/*.test.{ts,tsx}"],
      css: false,
    },
  };
});
