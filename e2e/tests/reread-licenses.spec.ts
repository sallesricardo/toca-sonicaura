import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("Configurações > Escanear: reler as licenças dos arquivos mostra o resumo no topo", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: "Configurações", exact: true }).click();
  await page.getByRole("navigation", { name: "Seções de configurações" }).getByRole("button", { name: "Escanear", exact: true }).click();
  await page.getByRole("button", { name: "Reler licenças dos arquivos" }).click();
  await expect(page.getByText(/Licenças relidas · \d+ arquivos/)).toBeVisible({ timeout: 15_000 });
});
