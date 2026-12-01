import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { openAndScan, seed, openSettings, authHeaders } from "../support";

test("ações em massa: lixeira e restauração de várias faixas", async ({ page }) => {
  await seed();
  await openAndScan(page);
  await page.getByRole("button", { name: "Selecionar", exact: true }).click();
  await page.getByLabel("Selecionar Roxanne").check();
  await page.getByLabel("Selecionar Yesterday").check();
  await expect(page.getByText("2 selecionada(s)")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Mover para a lixeira" }).click();
  await expect(page.getByText("2 faixa(s) movidas para a lixeira.")).toBeVisible();
  await expect(page.getByText("4 resultado(s)")).toBeVisible();

  await openSettings(page, "Lixeira");
  await expect(page.getByText("2 arquivo(s) na lixeira")).toBeVisible();
  await page.getByLabel("Selecionar todas").check();
  await page.getByRole("button", { name: "Restaurar selecionadas" }).click();
  await expect(page.getByText("A lixeira está vazia.")).toBeVisible();
});

test("editar metadados em massa grava nos arquivos e atualiza a fila", async ({ page, request }) => {
  await seed();
  await openAndScan(page);
  const search = page.getByLabel("Buscar", { exact: true });
  await search.fill("beatles");
  await expect(page.getByText("3 resultado(s)")).toBeVisible();
  await page.getByRole("button", { name: /Hey Jude/ }).first().click(); // entra na fila
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Selecionar", exact: true }).click();
  await page.getByRole("button", { name: "Selecionar carregadas" }).click();
  await page.getByRole("button", { name: "Editar metadados" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Revisar" })).toBeDisabled(); // nada marcado ainda
  await dialog.getByLabel("Alterar Artista", { exact: true }).check();
  await dialog.getByLabel("Artista", { exact: true }).fill("Os Beatles");
  await dialog.getByLabel("Alterar Ano", { exact: true }).check();
  await dialog.getByLabel("Ano", { exact: true }).fill("1999");
  await dialog.getByRole("button", { name: "Revisar" }).click();
  await expect(dialog.getByText("Os Beatles")).toBeVisible();
  await dialog.getByRole("button", { name: "Aplicar a 3 faixa(s)" }).click();
  await expect(dialog.getByText("3 faixa(s) atualizada(s)")).toBeVisible({ timeout: 30_000 });
  await dialog.getByRole("button", { name: "Fechar" }).click();

  const artists: { nome: string; total_faixas: number }[] = await (await request.get(`${API}/api/artists?limit=100`, { headers: await authHeaders() })).json();
  expect(artists.find((a) => a.nome === "Os Beatles")?.total_faixas).toBe(3);
  expect(artists.some((a) => a.nome === "The Beatles")).toBe(false);
  const tracks: { ano: number }[] = await (await request.get(`${API}/api/tracks?q=beatles`, { headers: await authHeaders() })).json();
  expect(new Set(tracks.map((t) => t.ano))).toEqual(new Set([1999]));
  await expect(page.locator("div.border-t").last().getByText("Os Beatles")).toBeVisible(); // player/fila
});

test("selecionar todas as faixas do filtro vai além da primeira página", async ({ page, request }) => {
  await seed(110); // 116 faixas, mas a tela carrega 100 por vez
  await openAndScan(page, 116);
  await page.getByRole("button", { name: "Selecionar", exact: true }).click();
  await page.getByRole("button", { name: /Selecionar todas \(116\)/ }).click();
  await expect(page.getByText("116 selecionada(s)")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Editar metadados" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Alterar Gênero", { exact: true }).check();
  await dialog.getByLabel("Gênero", { exact: true }).fill("Teste");
  await dialog.getByRole("button", { name: "Revisar" }).click();
  await dialog.getByRole("button", { name: "Aplicar a 116 faixa(s)" }).click();
  await expect(dialog.getByText("116 faixa(s) atualizada(s)")).toBeVisible({ timeout: 90_000 });
  const stats = await (await request.get(`${API}/api/stats`, { headers: await authHeaders() })).json();
  expect(stats.generos).toEqual([{ valor: "Teste", total: 116 }]);
});
