import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import { expect, type BrowserContext, type Page } from "@playwright/test";
import { API, WEB, backendDir, backendEnv, python, workDir } from "./env";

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

export const TEST_USER = "tester";
export const TEST_PASSWORD = "senha12345";

/** Cria a conta de teste (a primeira vira admin; depois do cadastro fechado só faz login) e devolve o token. */
export async function authToken(username = TEST_USER, password = TEST_PASSWORD): Promise<string> {
  const json = { "Content-Type": "application/json" };
  const body = JSON.stringify({ username, password });
  await fetch(`${API}/api/auth/register`, { method: "POST", headers: json, body }).catch(() => {});
  const res = await fetch(`${API}/api/auth/login`, { method: "POST", headers: json, body });
  if (!res.ok) throw new Error(`login de teste falhou (HTTP ${res.status})`);
  return (await res.json()).access_token;
}

/** Cabeçalho para chamar a API direto dos testes (a API recusa tudo sem login). */
export async function authHeaders(): Promise<{ Authorization: string }> {
  return { Authorization: `Bearer ${await authToken()}` };
}

/** Deixa a página (ou o contexto) já logada: entra pelo próprio endereço do app (passa pelo proxy do
 *  Next) e o cookie de sessão fica no contexto. O app só mostra a tela de login sem a sessão. */
export async function authenticate(target: Page | BrowserContext, username = TEST_USER): Promise<void> {
  const ctx = "context" in target && typeof target.context === "function" ? target.context() : (target as BrowserContext);
  const data = { username, password: TEST_PASSWORD };
  await ctx.request.post(`${WEB}/api/auth/register`, { data }).catch(() => {});
  const res = await ctx.request.post(`${WEB}/api/auth/login`, { data });
  if (!res.ok()) throw new Error(`login de teste falhou (HTTP ${res.status()})`);
}

/** Escaneia pela engrenagem (Configurações > Escanear), volta à Biblioteca e espera as faixas aparecerem. */
export async function scanLibrary(page: Page, total = 6): Promise<void> {
  await page.getByRole("button", { name: "Configurações", exact: true }).click();
  await page.getByRole("navigation", { name: "Seções de configurações" }).getByRole("button", { name: "Escanear", exact: true }).click();
  await page.getByRole("button", { name: "Escanear biblioteca" }).click();
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await expect(page.getByText(`${total} resultado(s)`)).toBeVisible({ timeout: 60_000 });
}

/** Entra (por token), abre o app, escaneia a biblioteca e espera as faixas aparecerem. */
export async function openAndScan(page: Page, total = 6): Promise<void> {
  await authenticate(page);
  await page.goto("/");
  await scanLibrary(page, total);
}

/** Cadastra a primeira conta pela própria tela de login e entra. */
export async function signUpViaScreen(page: Page, username = TEST_USER, password = TEST_PASSWORD): Promise<void> {
  await page.getByRole("button", { name: "Criar conta" }).click();
  await page.getByLabel("Usuário", { exact: true }).fill(username);
  await page.getByLabel("Senha").fill(password);
  await page.getByRole("button", { name: "Cadastrar e entrar" }).click();
  await expect(page.getByRole("button", { name: new RegExp(`${username} · Sair`) })).toBeVisible();
}

/** Abre as Configurações (engrenagem) e escolhe a seção. */
export async function openSettings(page: Page, section: "Escanear" | "Lixeira" | "Organizar" | "Duplicatas" | "Licenças" | "Estatísticas" | "Atividade" | "Usuários"): Promise<void> {
  await page.getByRole("button", { name: "Configurações", exact: true }).click();
  await page.getByRole("navigation", { name: "Seções de configurações" }).getByRole("button", { name: section }).click();
}

/** Abre o menu de três pontinhos da faixa e escolhe a ação (ex.: "Editar metadados"). */
export async function rowAction(page: Page, title: string, action: string): Promise<void> {
  await page.getByRole("button", { name: `Ações de ${title}` }).first().click();
  await page.getByRole("menuitem", { name: action }).click();
}
