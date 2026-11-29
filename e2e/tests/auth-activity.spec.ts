import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("cadastro/login pelo diálogo e registro das ações na aba Atividade", async ({ page }) => {
  await openAndScan(page);

  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await page.getByRole("button", { name: "Criar conta" }).click();
  await page.getByLabel("Usuário").fill("tester");
  await page.getByLabel("Senha").fill("senha12345");
  await page.getByRole("button", { name: "Cadastrar e entrar" }).click();
  await expect(page.getByRole("button", { name: /tester · Sair/ })).toBeVisible();

  // uma ação administrativa já logado: mover uma faixa para a lixeira
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: /Mover Roxanne para a lixeira/ }).click();
  await expect(page.getByText("“Roxanne” foi para a lixeira.")).toBeVisible();

  await page.getByRole("button", { name: "Atividade" }).click();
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
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await page.getByLabel("Usuário").fill("ninguem");
  await page.getByLabel("Senha").fill("errada");
  await page.getByRole("button", { name: "Entrar", exact: true }).last().click();
  await expect(page.getByRole("alert").filter({ hasText: "incorretos" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Atividade" }).click();
  await expect(page.locator("li").getByText("Login falhou").first()).toBeVisible();
});
