import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test("licença em massa: aplica a várias faixas e aparece como tag", async ({ page }) => {
  await seed();
  await openAndScan(page); // a primeira conta é admin

  await page.getByRole("button", { name: "Selecionar", exact: true }).click();
  await page.getByLabel("Selecionar Roxanne").check();
  await page.getByLabel("Selecionar Yesterday").check();
  await page.getByRole("button", { name: "Licença…" }).click();

  const dialog = page.getByRole("dialog", { name: "Licença em massa" });
  await expect(dialog.getByRole("button", { name: "Aplicar" })).toBeDisabled(); // nada escolhido
  await dialog.getByLabel("Licença", { exact: true }).selectOption({ label: "CC-BY-4.0 — Creative Commons Atribuição 4.0 Internacional" });
  await dialog.getByLabel("Edição dos metadados").selectOption({ label: "Bloquear edição" });
  await dialog.getByRole("button", { name: "Aplicar" }).click();

  await expect(page.getByText("2 faixa(s) atualizadas.")).toBeVisible();
  await expect(page.locator('[title="Licença: CC-BY-4.0"]')).toHaveCount(2);
});
