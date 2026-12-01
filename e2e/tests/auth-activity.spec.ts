import { expect, test } from "@playwright/test";
import { openSettings, scanLibrary, seed, signUpViaScreen } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("cadastro pela tela de login e registro das ações na aba Atividade", async ({ page }) => {
  await page.goto("/");
  await signUpViaScreen(page, "tester", "senha12345");
  await scanLibrary(page);

  // uma ação administrativa já logado: mover uma faixa para a lixeira
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: /Mover Roxanne para a lixeira/ }).click();
  await expect(page.getByText("“Roxanne” foi para a lixeira.")).toBeVisible();

  await openSettings(page, "Atividade");
  const rows = page.locator("li");
  await expect(rows.getByText("Login", { exact: true }).first()).toBeVisible();
  await expect(rows.getByText("Enviada à lixeira").first()).toBeVisible();
  await expect(rows.getByText("Scan concluído").first()).toBeVisible();

  await page.getByLabel("Filtrar por ação").selectOption("track_trashed");
  await expect(page.getByText("1 registro(s)")).toBeVisible();
  await expect(rows.getByText("por tester")).toBeVisible();
});

test("senha errada é recusada e fica registrada como login falho", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Usuário").fill("ninguem");
  await page.getByLabel("Senha").fill("errada");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "incorretos" })).toBeVisible();
  // o registro só é visível para quem está logado: cria a conta e confere na Atividade
  await signUpViaScreen(page);
  await openSettings(page, "Atividade");
  await expect(page.locator("li").getByText("Login falhou").first()).toBeVisible();
});
