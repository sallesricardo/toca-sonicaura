import { defineConfig } from "@playwright/test";
import { API, BACKEND_PORT, MB_STUB_PORT, FRONTEND_PORT, WEB, backendDir, backendEnv, frontendDir, python } from "./env";

// Os testes compartilham um único backend/banco: rodam um por vez e cada um recria o seu estado.
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: WEB,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    launchOptions: { args: ["--autoplay-policy=no-user-gesture-required"] },
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
  webServer: [
    {
      command: `node mb-stub.js ${MB_STUB_PORT}`,
      cwd: __dirname,
      url: `http://127.0.0.1:${MB_STUB_PORT}/ws/2/recording`,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: `"${python}" -m alembic upgrade head && "${python}" -m uvicorn app.main:app --port ${BACKEND_PORT}`,
      cwd: backendDir,
      env: backendEnv,
      url: `${API}/api/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      // o destino do proxy (/api/* -> backend) é gravado no build: precisa apontar para o backend de teste
      command: `npm run build && npm run start -- -p ${FRONTEND_PORT}`,
      cwd: frontendDir,
      env: { BACKEND_URL: API },
      url: WEB,
      reuseExistingServer: !process.env.CI,
      timeout: 300_000,
    },
  ],
});
