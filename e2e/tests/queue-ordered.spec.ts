import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { authHeaders, openAndScan, seed } from "../support";

test("fila normal: independente da lista, 30 à frente, +20 por vez e histórico para voltar", async ({ page, request }) => {
  await seed(120); // 126 faixas: a lista na tela só carrega 100 por página
  await openAndScan(page);
  await page.getByLabel("Ordenar por").selectOption("titulo");
  // as faixas do teste são curtas: pausa logo após tocar para a fila não andar sozinha
  const pause = () => page.getByRole("button", { name: "Pausar" }).click({ timeout: 5_000 }).catch(() => {});
  const heading = (n: number) => page.getByRole("heading", { name: `Fila (${n})` });
  const rows = page.getByRole("list").locator("li").filter({ has: page.getByRole("button", { name: /^Tocar / }) });
  const titles = () => rows.evaluateAll((els) => els.map((e) => e.querySelector("button[aria-label^='Tocar ']")!.getAttribute("aria-label")!.replace("Tocar ", "")));

  // tocar uma faixa: ela e as 30 seguintes (e não a lista carregada inteira)
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await pause();
  await page.getByRole("button", { name: "Fila", exact: true }).click();
  await expect(heading(31)).toBeVisible();
  expect((await titles()).slice(0, 3)).toEqual(["Halo", "Hey Jude", "Let It Be"]); // a ordem da lista

  // ir para o fim: faltam menos de 30, entram mais 20 por vez (aqui duas levas) e as já tocadas ficam
  await rows.last().getByRole("button", { name: /^Tocar / }).click();
  await pause();
  await expect(heading(71)).toBeVisible();
  expect((await titles())[0]).toBe("Halo"); // o histórico (até 30) continua na fila

  // clicar numa faixa que não é a próxima recomeça a fila a partir dela
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await page.getByRole("button", { name: /x050/ }).first().click();
  await pause();
  await page.getByRole("button", { name: "Fila", exact: true }).click();
  await expect(heading(31)).toBeVisible();
  expect((await titles())[0]).toBe("x050");

  // clicar justamente na próxima só avança: o histórico fica e, faltando menos de 30, entram mais 20
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await page.getByRole("button", { name: /x051/ }).first().click();
  await pause();
  await page.getByRole("button", { name: "Fila", exact: true }).click();
  await expect(heading(51)).toBeVisible();
  expect((await titles())[0]).toBe("x050");

  // a origem (filtros, ordem e até onde a fila foi) vai para o servidor
  await expect
    .poll(async () => (await (await request.get(`${API}/api/queue`, { headers: await authHeaders() })).json()).source, { timeout: 15_000 })
    .toMatchObject({ sort: "titulo", order: "asc", offset: 107 });
});
