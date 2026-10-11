import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";
import { prepareSimulatedTools } from "./e2e/ferramentas-simuladas";

// Servidor real (python -m alterlife) com pasta de dados temporária e a interface compilada (npm run build).
// A variável é fixada no processo principal para os workers herdarem a mesma pasta.
process.env.ALTERLIFE_E2E_DATA ??= mkdtempSync(join(tmpdir(), "alterlife-e2e-"));
const port = Number(process.env.ALTERLIFE_E2E_PORT ?? 8795);
const python =
  process.env.ALTERLIFE_PYTHON ??
  (process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "../backend/.venv/bin/python");
// Etapa 3: vTower e TVideo SIMULADOS (pastas falsas na pasta de dados do teste), por um alterlife.toml só do E2E.
const e2eConfig = prepareSimulatedTools(process.env.ALTERLIFE_E2E_DATA, python);

export default defineConfig({
  testDir: "e2e",
  timeout: 240_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    headless: true,
    launchOptions: { args: ["--mute-audio"] },
    baseURL: `http://127.0.0.1:${port}`,
    viewport: { width: 1366, height: 768 },
    screenshot: "only-on-failure",
    locale: "pt-BR",
  },
  // ALTERLIFE_E2E_CHANNEL=msedge ou chrome usa o navegador já instalado (útil no Windows, sem download).
  projects: [
    {
      name: process.env.ALTERLIFE_E2E_CHANNEL ?? "chromium",
      use: { browserName: "chromium", channel: process.env.ALTERLIFE_E2E_CHANNEL || undefined },
    },
  ],
  webServer: {
    command: `"${python}" -m alterlife --port ${port} --data-dir "${process.env.ALTERLIFE_E2E_DATA}"`,
    cwd: "../backend",
    env: { PYTHONPATH: "src", ALTERLIFE_CONFIG: e2eConfig },
    url: `http://127.0.0.1:${port}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
