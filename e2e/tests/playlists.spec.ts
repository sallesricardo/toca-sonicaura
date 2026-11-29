import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("playlists: criar, adicionar, reordenar, tocar, renomear, salvar a fila e apagar", async ({ page }) => {
  await openAndScan(page);

  // cria a playlist já adicionando uma faixa
  await page.getByRole("button", { name: "Adicionar Halo a uma playlist" }).click();
  const dialog = page.getByRole("dialog", { name: "Adicionar à playlist" });
  await dialog.getByLabel("Nome da nova playlist").fill("Favoritas");
  await dialog.getByRole("button", { name: "Criar e adicionar" }).click();
  await expect(page.getByText("1 faixa(s) adicionada(s) a “Favoritas”")).toBeVisible();

  // adiciona outra a uma playlist existente
  await page.getByRole("button", { name: "Adicionar Roxanne a uma playlist" }).click();
  await page.getByRole("dialog", { name: "Adicionar à playlist" }).getByRole("button", { name: /Favoritas/ }).click();
  await expect(page.getByText("1 faixa(s) adicionada(s) a “Favoritas”").first()).toBeVisible();

  // repetir a mesma faixa não duplica
  await page.getByRole("button", { name: "Adicionar Roxanne a uma playlist" }).click();
  await page.getByRole("dialog", { name: "Adicionar à playlist" }).getByRole("button", { name: /Favoritas/ }).click();
  await expect(page.getByText("0 faixa(s) adicionada(s) a “Favoritas” (1 já estava lá)")).toBeVisible();

  // abre na aba Playlists e reordena
  await page.getByRole("button", { name: "Playlists", exact: true }).click();
  await page.getByRole("button", { name: /Favoritas/ }).click();
  const items = page.getByRole("list", { name: "Faixas de Favoritas" }).getByRole("listitem");
  await expect(items).toHaveCount(2);
  await expect(items.first()).toContainText("Halo");
  await page.getByRole("button", { name: "Mover Roxanne para cima" }).click();
  await expect(items.first()).toContainText("Roxanne");

  // a ordem persiste depois de recarregar
  await page.reload();
  await page.getByRole("button", { name: "Playlists", exact: true }).click();
  await page.getByRole("button", { name: /Favoritas/ }).click();
  await expect(items.first()).toContainText("Roxanne");

  // toca a playlist inteira, na ordem
  await page.getByRole("button", { name: "Tocar", exact: true }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await expect(page).toHaveTitle(/Roxanne/);
  await expect(page.getByRole("button", { name: "Fila de reprodução" })).toContainText("2");

  // renomeia
  await page.getByRole("button", { name: "Renomear" }).click();
  await page.getByLabel("Nome da playlist").fill("Clássicas");
  await page.getByRole("button", { name: "Salvar" }).click();
  await expect(page.getByRole("heading", { name: "Clássicas" })).toBeVisible();

  // remove uma faixa
  await page.getByRole("button", { name: "Remover Halo da playlist" }).click();
  await expect(page.getByRole("list", { name: "Faixas de Clássicas" }).getByRole("listitem")).toHaveCount(1);

  // a fila vira outra playlist
  await page.getByRole("button", { name: "Fila de reprodução" }).click();
  await page.getByRole("button", { name: "Salvar como playlist" }).click();
  await page.getByRole("dialog", { name: "Adicionar à playlist" }).getByLabel("Nome da nova playlist").fill("Da fila");
  await page.getByRole("dialog", { name: "Adicionar à playlist" }).getByRole("button", { name: "Criar e adicionar" }).click();
  await expect(page.getByText("2 faixa(s) adicionada(s) a “Da fila”")).toBeVisible();

  // apaga (com confirmação); as músicas continuam na biblioteca
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Apagar" }).click();
  await expect(page.getByText("Playlist apagada.")).toBeVisible();
  await expect(page.getByRole("button", { name: /Clássicas/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Da fila/ })).toBeVisible();
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await expect(page.getByText("6 resultado(s)")).toBeVisible();

  // tudo ficou registrado na atividade
  await page.getByRole("button", { name: "Atividade" }).click();
  const rows = page.locator("li"); // o filtro da aba também lista esses nomes em <option>
  await expect(rows.getByText("Playlist criada").first()).toBeVisible();
  await expect(rows.getByText("Faixas adicionadas à playlist").first()).toBeVisible();
  await expect(rows.getByText("Playlist apagada").first()).toBeVisible();
});
