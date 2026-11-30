import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import { expect, type Page } from "@playwright/test";
import { API, backendDir, backendEnv, python, workDir } from "./env";

/** Espera o backend terminar qualquer scan/detecção em andamento (do teste anterior). */
async function waitScanIdle(): Promise<void> {
  const deadline = Date.now() + 60_000;
  while (Date.now() < deadline) {
    try {
      const st = await (await fetch(`${API}/api/scan/status`)).json();
      if (st.state !== "running") return;
    } catch {
      return; // backend ainda subindo: nada a esperar
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error("o scan do teste anterior não terminou");
}

/** Zera o banco e recria a biblioteca de teste (6 MP3; `many` acrescenta WAVs extras). */
export async function seed(many = 0): Promise<void> {
  // Sem isso, um job ainda rodando do teste anterior grava em cima do banco recém-zerado
  // (ou faz o novo "Escanear" ser ignorado com 409) e o teste fica intermitente.
  await waitScanIdle();
  fs.mkdirSync(workDir, { recursive: true });
  execFileSync(python, ["scripts/e2e_seed.py", ...(many ? ["--many", String(many)] : [])], {
    cwd: backendDir,
    env: { ...process.env, ...backendEnv, PYTHONPATH: backendDir },
    stdio: "pipe",
  });
}

/** Abre o app, escaneia a biblioteca e espera as faixas aparecerem. */
export async function openAndScan(page: Page, total = 6): Promise<void> {
  await page.goto("/");
  await page.getByRole("button", { name: "Escanear biblioteca" }).click();
  await expect(page.getByText(`${total} resultado(s)`)).toBeVisible({ timeout: 60_000 });
}

/** Abre a tela Admin e escolhe a seção (Lixeira, Organizar ou Atividade). */
export async function openAdmin(page: Page, section: "Lixeira" | "Organizar" | "Atividade" | "Usuários"): Promise<void> {
  await page.getByRole("button", { name: "Admin", exact: true }).click();
  await page.getByRole("navigation", { name: "Administração" }).getByRole("button", { name: section }).click();
}
