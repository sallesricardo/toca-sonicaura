import { expect, test } from "@playwright/test";
import { openAndScan, openSettings, seed } from "../support";

test("licenças: cadastrar, atribuir a uma faixa, proteger contra edição e ver nas informações", async ({ page }) => {
  await seed();
  await openAndScan(page); // a primeira conta (tester) é admin

  // cadastro: as CC já vêm prontas; cria mais uma
  await openSettings(page, "Licenças");
  const list = page.getByRole("list", { name: "Licenças" });
  await expect(list).toContainText("CC-BY-4.0");
  const code = `PROPRIA-${Date.now()}`;
  await page.getByLabel("Código").fill(code);
  await page.getByLabel("Nome", { exact: true }).fill("Minha licença");
  await page.getByLabel("Link da licença").fill("javascript:alert(1)");
  await page.getByLabel("Texto de exibição").fill("Obra autoral");
  await page.getByRole("button", { name: "Criar licença" }).click();
  await expect(page.getByText(/link precisa começar com http/i)).toBeVisible(); // recusa links perigosos
  await page.getByLabel("Link da licença").fill("https://exemplo.org/licenca");
  await page.getByRole("button", { name: "Criar licença" }).click();
  await expect(list).toContainText(code);

  // atribui a CC-BY-4.0 a "Halo", com a origem, e marca como não editável
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await page.getByRole("button", { name: "Ações de Halo" }).first().click();
  await page.getByRole("menuitem", { name: "Licença e origem" }).click();
  const dialog = page.getByRole("dialog", { name: "Licença e origem" });
  await dialog.getByLabel("Licença", { exact: true }).selectOption({ label: "CC-BY-4.0 — Creative Commons Atribuição 4.0 Internacional" });
  await expect(dialog.getByText("Licenciada sob CC BY 4.0")).toBeVisible();
  await dialog.getByLabel("Link de onde foi baixada").fill("https://musica.example/halo");
  await dialog.getByLabel(/Permitir editar/).uncheck();
  await dialog.getByRole("button", { name: "Salvar" }).click();
  await expect(dialog).toHaveCount(0);

  // a licença aparece como tag ao lado do título, só na faixa que a tem
  await expect(page.locator('[title="Licença: CC-BY-4.0"]')).toHaveCount(1);

  // a edição fica bloqueada no menu
  await page.getByRole("button", { name: "Ações de Halo" }).first().click();
  await expect(page.getByRole("menuitem", { name: "Editar metadados" })).toHaveAttribute("aria-disabled", "true");
  await page.getByRole("menuitem", { name: "Informações" }).click();
  const info = page.getByRole("dialog", { name: "Informações do arquivo" });
  await expect(info.getByRole("link", { name: /Atribuição 4.0/ })).toHaveAttribute("href", /creativecommons\.org/);
  await expect(info.getByRole("link", { name: "https://musica.example/halo" })).toBeVisible();
  await expect(info.getByText("Licenciada sob CC BY 4.0")).toBeVisible();
  await page.keyboard.press("Escape");

  // licença em uso não pode ser excluída
  await openSettings(page, "Licenças");
  await expect(page.getByRole("button", { name: "Excluir CC-BY-4.0" })).toBeDisabled();
  await page.getByRole("button", { name: `Excluir ${code}` }).click();
  await expect(page.getByText(`Licença “${code}” excluída.`)).toBeVisible();
});
