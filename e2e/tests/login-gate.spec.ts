import { expect, test } from "@playwright/test";
import { API, WEB } from "../env";
import { openAndScan, seed, TEST_PASSWORD, TEST_USER } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("sem login só aparece a tela de login e a API recusa tudo", async ({ page, request }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Toca SonicAura" })).toBeVisible();
  await expect(page.getByLabel("Usuário", { exact: true })).toBeVisible();
  // nada do app: nem abas, nem biblioteca, nem player
  await expect(page.getByRole("button", { name: "Biblioteca" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Escanear biblioteca" })).toHaveCount(0);
  await expect(page.getByText("Nada tocando")).toHaveCount(0);

  for (const path of ["/api/tracks", "/api/stream/1", "/api/albums/1/cover", "/api/audit", "/api/playlists", "/api/users"]) {
    expect((await request.get(`${API}${path}`)).status(), path).toBe(401);
  }
  expect((await request.get(`${API}/api/health`)).status()).toBe(200);
});

test("entrar, manter a sessão ao recarregar e sair volta à tela de login", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Criar conta" }).click();
  await page.getByLabel("Usuário", { exact: true }).fill(TEST_USER);
  await page.getByLabel("Senha").fill(TEST_PASSWORD);
  await page.getByRole("button", { name: "Cadastrar e entrar" }).click();
  await expect(page.getByRole("button", { name: /tester · Sair/ })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("button", { name: /tester · Sair/ })).toBeVisible(); // sessão mantida

  await page.getByRole("button", { name: /tester · Sair/ }).click();
  await expect(page.getByLabel("Usuário", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Biblioteca" })).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel("Usuário", { exact: true })).toBeVisible(); // continua deslogado

  // depois da primeira conta o cadastro fecha: só "Entrar"
  await expect(page.getByRole("button", { name: "Criar conta" })).toHaveCount(0);
  await page.getByLabel("Usuário", { exact: true }).fill(TEST_USER);
  await page.getByLabel("Senha").fill(TEST_PASSWORD);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect(page.getByRole("button", { name: /tester · Sair/ })).toBeVisible();
});

test("sessão por cookie httpOnly: áudio/capas sem token na URL, seek pelo proxy e sessão que cai volta ao login", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  const src = await page.locator("audio").evaluate((a: HTMLAudioElement) => a.currentSrc);
  expect(src).toContain(`${WEB}/api/stream/`); // mesma origem, via proxy do Next
  expect(src).not.toContain("token=");

  // o token não está ao alcance do JavaScript
  expect(await page.evaluate(() => document.cookie)).not.toContain("sonicaura_session");
  expect(await page.evaluate(() => localStorage.getItem("sonicaura:token"))).toBeNull();
  const cookie = (await page.context().cookies()).find((c) => c.name === "sonicaura_session");
  expect(cookie?.httpOnly).toBe(true);

  // Range (seek) atravessa o proxy
  const ranged = await page.request.get(src, { headers: { Range: "bytes=0-99" } });
  expect(ranged.status()).toBe(206);
  expect((await ranged.body()).length).toBe(100);

  // sessão invalidada no meio do uso: a próxima chamada leva à tela de login
  await page.context().addCookies([{ name: "sonicaura_session", value: "invalido", url: WEB }]);
  await page.getByRole("button", { name: "Playlists", exact: true }).click(); // dispara chamadas à API
  await expect(page.getByLabel("Usuário", { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Sua sessão terminou")).toBeVisible();
});
