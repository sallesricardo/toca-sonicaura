import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("favoritas: marcar na lista e no player, ver na aba Favoritas, desmarcar e manter ao recarregar", async ({ page }) => {
  await openAndScan(page);
  const count = (n: number) => page.getByText(`${n} resultado(s)`).filter({ visible: true });
  const favTab = () => page.getByRole("button", { name: "Favoritas", exact: true });

  // sem favoritas ainda: aba vazia com orientação
  await favTab().click();
  await expect(page.getByText("Você ainda não favoritou nenhuma faixa")).toBeVisible();
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();

  // marca Halo pela lista
  await page.getByRole("button", { name: "Favoritar Halo" }).click();
  await expect(page.getByRole("button", { name: "Remover Halo das favoritas" })).toBeVisible();

  // a aba Favoritas mostra só ela
  await favTab().click();
  await expect(count(1)).toBeVisible();
  await expect(page.getByRole("button", { name: /Halo/ }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: /Roxanne/ })).toHaveCount(0);

  // toca outra faixa e favorita pelo atalho F: a aba passa a ter as duas
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await page.getByRole("button", { name: /Roxanne/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await page.keyboard.press("f");
  await expect(page.getByRole("button", { name: "Remover Roxanne das favoritas" }).first()).toBeVisible();
  await favTab().click();
  await expect(count(2)).toBeVisible();

  // desmarca Halo dentro da aba: some da lista
  await page.getByRole("button", { name: "Remover Halo das favoritas" }).click();
  await expect(count(1)).toBeVisible();
  await expect(page.getByRole("button", { name: /Halo/ })).toHaveCount(0);

  // continua marcado depois de recarregar a página
  await page.reload();
  await favTab().click();
  await expect(count(1)).toBeVisible();
  await expect(page.getByRole("button", { name: "Remover Roxanne das favoritas" }).first()).toBeVisible();
});

test("cabeçalho: abas Biblioteca, Fila, Playlists, Podcasts, Favoritas e Créditos; engrenagem por último; escanear fica nas Configurações", async ({ page }) => {
  await openAndScan(page);
  const tabs = page.getByRole("navigation", { name: "Seções" }).getByRole("button");
  await expect(tabs).toHaveText(["Biblioteca", "Fila", "Playlists", "Podcasts", "Favoritas", "Créditos"]);
  await expect(page.getByRole("banner").getByRole("button", { name: "Escanear biblioteca" })).toHaveCount(0);
  // a engrenagem é o último botão do cabeçalho
  const buttons = page.getByRole("banner").getByRole("button");
  await expect(buttons.last()).toHaveAccessibleName("Configurações");
});
