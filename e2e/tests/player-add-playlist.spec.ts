import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("player: botão adiciona a faixa que está tocando a uma playlist", async ({ page }) => {
  await openAndScan(page);
  await expect(page.getByRole("button", { name: /Adicionar .* à playlist/ })).toHaveCount(0); // nada tocando
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Adicionar Halo à playlist" }).click();
  const dlg = page.getByRole("dialog", { name: "Adicionar à playlist" });
  await dlg.getByLabel("Nome da nova playlist").fill("Do player");
  await dlg.getByRole("button", { name: "Criar e adicionar" }).click();

  await page.getByRole("button", { name: "Playlists", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Do player 1 faixa\(s\)/ })).toBeVisible();
});
