import { expect, test } from "@playwright/test";
import { openAndScan, openSettings, seed } from "../support";

test("URL: aba, seção de configurações e busca sobrevivem ao recarregar; voltar troca de aba", async ({ page }) => {
  await seed();
  await openAndScan(page);

  // busca e ordem da biblioteca vão para a URL
  await page.locator("#library-search").fill("Halo");
  await page.getByLabel("Ordenar por").selectOption({ label: "Ordem: título" });
  await expect(page).toHaveURL(/q=Halo/);
  await expect(page).toHaveURL(/ordem=titulo/);

  await page.reload();
  await expect(page.locator("#library-search")).toHaveValue("Halo");
  await expect(page.getByLabel("Ordenar por")).toHaveValue("titulo");

  // aba e seção de configurações
  await page.getByRole("button", { name: "Playlists", exact: true }).click();
  await expect(page).toHaveURL(/aba=playlists/);
  await openSettings(page, "Licenças");
  await expect(page).toHaveURL(/aba=configuracoes/);
  await expect(page).toHaveURL(/secao=licenses/);

  await page.reload();
  await expect(page.getByRole("list", { name: "Licenças" })).toBeVisible();

  // "voltar" volta à seção anterior e depois à aba anterior
  await page.goBack();
  await expect(page).not.toHaveURL(/secao=licenses/);
  await page.goBack();
  await expect(page).toHaveURL(/aba=playlists/);
});
