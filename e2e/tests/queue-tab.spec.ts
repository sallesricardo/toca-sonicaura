import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { authHeaders, openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("aba Fila: mostra a fila, reordena (botões e arrastar), remove e a ordem vai para o servidor", async ({ page, request }) => {
  await openAndScan(page);
  await page.getByLabel("Ordenar por").selectOption("titulo");
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Fila", exact: true }).click();
  await expect(page).toHaveURL(/aba=fila/);
  const rows = page.getByRole("list").locator("li").filter({ has: page.getByRole("button", { name: /^Tocar / }) });
  await expect(rows).toHaveCount(6);
  await expect(page.getByRole("heading", { name: "Fila (6)" })).toBeVisible();

  const titles = async () => rows.evaluateAll((els) => els.map((e) => e.querySelector("button[aria-label^='Tocar ']")!.getAttribute("aria-label")!.replace("Tocar ", "")));
  const before = await titles();
  const first = before[0], second = before[1];

  // descer a primeira faixa troca com a segunda
  await page.getByRole("button", { name: `Descer ${first}` }).click();
  await expect.poll(titles).toEqual([second, first, ...before.slice(2)]);

  // arrastar a última para o topo
  const last = before[before.length - 1];
  await rows.last().dragTo(rows.first());
  await expect.poll(async () => (await titles())[0]).toBe(last);

  // remover uma faixa que não está tocando
  const target = (await titles()).find((t) => !/Halo/.test(t))!;
  await page.getByRole("button", { name: `Remover ${target} da fila` }).click();
  await expect(rows).toHaveCount(5);

  // a nova ordem é a que fica salva no servidor
  const order = await titles();
  await expect
    .poll(async () => (await (await request.get(`${API}/api/queue`, { headers: await authHeaders() })).json()).ids.length, { timeout: 15_000 })
    .toBe(5);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Fila (5)" })).toBeVisible();
  expect(await titles()).toEqual(order);
});

test("aba Fila: a barra de ações fica fixa ao rolar e 'Ir para a atual' leva até a faixa tocando", async ({ page }) => {
  await seed(30); // WAVs extras: a fila passa de uma tela
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: "Fila", exact: true }).click();

  const heading = page.getByRole("heading", { name: /^Fila \(/ });
  await page.locator("main").evaluate((m) => (m.scrollTop = m.scrollHeight));
  await expect(heading).toBeInViewport(); // acompanha a rolagem
  await page.getByRole("button", { name: "Ir para a atual" }).click();
  const current = page.getByRole("button", { name: "Tocar Halo" });
  await expect(current).toHaveAttribute("aria-current", "true");
  await expect(current).toBeInViewport();
});
