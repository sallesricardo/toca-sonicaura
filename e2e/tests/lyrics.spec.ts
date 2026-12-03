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

test("Letra sincronizada: acompanha a faixa que está tocando e permite ir para uma linha", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  await rowAction(page, "Halo", "Letra");
  const dialog = page.getByRole("dialog", { name: "Letra" });
  await dialog.getByRole("button", { name: "Buscar letra online" }).click();
  const list = dialog.getByRole("list", { name: "Letra sincronizada" });
  await expect(list.getByRole("button", { name: "Verso de teste" })).toHaveAttribute("aria-current", "true", { timeout: 10_000 });

  // clicar numa linha leva o player até ela (3 s) e a linha passa a ser a atual
  await list.getByRole("button", { name: "Segundo verso" }).click();
  await expect(list.getByRole("button", { name: "Segundo verso" })).toHaveAttribute("aria-current", "true", { timeout: 10_000 });
});
