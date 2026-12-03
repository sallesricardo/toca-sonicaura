import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test("créditos: faixa licenciada aparece com título, autor, fonte e licença", async ({ page }) => {
  await seed();
  await openAndScan(page);

  await page.getByRole("button", { name: "Créditos", exact: true }).click();
  await expect(page.getByText("Nenhuma música tem licença cadastrada ainda.")).toBeVisible();

  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await page.getByRole("button", { name: "Ações de Halo" }).first().click();
  await page.getByRole("menuitem", { name: "Licença e origem" }).click();
  const dialog = page.getByRole("dialog", { name: "Licença e origem" });
  await dialog.getByLabel("Licença", { exact: true }).selectOption({ label: "CC-BY-4.0 — Creative Commons Atribuição 4.0 Internacional" });
  await dialog.getByLabel("Link de onde foi baixada").fill("https://musica.example/halo");
  await dialog.getByRole("button", { name: "Salvar" }).click();
  await expect(dialog).toHaveCount(0);

  await page.getByRole("button", { name: "Créditos", exact: true }).click();
  const section = page.getByRole("region", { name: "Créditos" });
  await expect(section.getByText("Halo", { exact: true })).toBeVisible();
  await expect(section.getByRole("link", { name: "https://musica.example/halo" })).toBeVisible();
  await expect(section.getByText("(CC-BY-4.0)")).toBeVisible();
  await expect(section.getByRole("button", { name: /Baixar créditos/ })).toBeEnabled();
});
