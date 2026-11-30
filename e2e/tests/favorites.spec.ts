import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("favoritas: marcar na lista e no player, filtrar, desmarcar e manter ao recarregar", async ({ page }) => {
  await openAndScan(page);

  // marca Halo pela lista
  await page.getByRole("button", { name: "Favoritar Halo" }).click();
  await expect(page.getByRole("button", { name: "Remover Halo das favoritas" })).toBeVisible();

  // filtro: só as favoritas
  await page.getByRole("button", { name: "♥ Favoritas" }).click();
  await expect(page.getByText("1 resultado(s)")).toBeVisible();
  await expect(page.getByRole("button", { name: /Halo/ }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: /Roxanne/ })).toHaveCount(0);

  // toca outra faixa (fora do filtro) e favorita pelo atalho F: a lista filtrada passa a ter as duas
  await page.getByRole("button", { name: /♥ Favoritas/ }).click(); // desliga o filtro
  await page.getByRole("button", { name: /Roxanne/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await page.keyboard.press("f");
  await expect(page.getByRole("button", { name: "Remover Roxanne das favoritas" }).first()).toBeVisible();
  await page.getByRole("button", { name: "♥ Favoritas" }).click();
  await expect(page.getByText("2 resultado(s)")).toBeVisible();

  // desmarca Halo com o filtro ligado: some da lista
  await page.getByRole("button", { name: "Remover Halo das favoritas" }).click();
  await expect(page.getByText("1 resultado(s)")).toBeVisible();
  await expect(page.getByRole("button", { name: /Halo/ })).toHaveCount(0);

  // continua marcado depois de recarregar a página
  await page.reload();
  await page.getByRole("button", { name: "♥ Favoritas" }).click();
  await expect(page.getByText("1 resultado(s)")).toBeVisible();
  await expect(page.getByRole("button", { name: "Remover Roxanne das favoritas" }).first()).toBeVisible();
});
