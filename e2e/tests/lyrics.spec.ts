import { expect, test } from "@playwright/test";
import { openAndScan, rowAction, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("Letra: buscar online, ver guardada ao reabrir e remover", async ({ page }) => {
  await openAndScan(page);
  await rowAction(page, "Halo", "Letra");
  const dialog = page.getByRole("dialog", { name: "Letra" });
  await expect(dialog.getByText("Ainda não há letra guardada")).toBeVisible();
  await dialog.getByRole("button", { name: "Buscar letra online" }).click();
  await expect(dialog.getByText("Verso de teste")).toBeVisible();
  await expect(dialog.getByText("[00:01.00]")).toHaveCount(0); // sem marcas de tempo
  await dialog.getByRole("button", { name: "Fechar" }).click();

  // reabrir mostra a letra guardada, sem buscar de novo
  await rowAction(page, "Halo", "Letra");
  await expect(dialog.getByText("Segundo verso")).toBeVisible();
  await dialog.getByRole("button", { name: "Remover a letra guardada" }).click();
  await expect(dialog.getByText("Ainda não há letra guardada")).toBeVisible();
});
