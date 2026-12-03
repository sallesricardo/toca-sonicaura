import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test("ordenação: mais tocadas e tocadas recentemente pedem ao backend e começam decrescentes", async ({ page }) => {
  await seed();
  await openAndScan(page);

  for (const [label, sort] of [["Ordem: mais tocadas", "tocadas"], ["Ordem: tocadas recentemente", "recentes"]]) {
    const request = page.waitForRequest((r) => r.url().includes("/api/tracks?") && r.url().includes(`sort=${sort}`) && r.url().includes("order=desc"));
    await page.getByLabel("Ordenar por").selectOption({ label });
    await request;
    await expect(page.getByRole("button", { name: "Ordem decrescente" })).toBeVisible();
    await expect(page.getByRole("button", { name: /Ações de Halo/ }).first()).toBeVisible();
  }
});
