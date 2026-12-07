import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { authHeaders, openAndScan, seed } from "../support";

test("aleatório: a fila vira a ordem real, o anterior volta e a fila é reabastecida pelo servidor", async ({ page, request }) => {
  await seed(120); // a biblioteca passa de uma página (100): o aleatório precisa sortear no servidor
  await openAndScan(page);
  await page.getByLabel("Ordenar por").selectOption("titulo");
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  // as faixas do teste são curtas: pausa logo após tocar para a fila não andar sozinha
  const pause = () => page.getByRole("button", { name: "Pausar" }).click({ timeout: 5_000 }).catch(() => {});
  await pause();
  await page.getByRole("button", { name: "Ordem aleatória" }).click();
  await page.getByRole("button", { name: "Fila", exact: true }).click();
  const rows = page.getByRole("list").locator("li").filter({ has: page.getByRole("button", { name: /^Tocar / }) });
  const titles = () => rows.evaluateAll((els) => els.map((e) => e.querySelector("button[aria-label^='Tocar ']")!.getAttribute("aria-label")!.replace("Tocar ", "")));
  await expect(page.getByRole("heading", { name: "Fila (101)" })).toBeVisible();
  const shuffled = await titles();
  expect(shuffled[0]).toBe("Halo"); // a faixa tocando fica no topo
  expect([...shuffled].sort()).not.toEqual(shuffled); // e o resto foi embaralhado

  // "próxima" segue a ordem da fila e "anterior" volta de verdade (antes era um sorteio a cada clique)
  await page.getByRole("button", { name: "Próxima" }).click();
  await pause();
  await expect(page.getByRole("button", { name: `Tocar ${shuffled[1]}` })).toHaveAttribute("aria-current", "true");
  await page.getByRole("button", { name: "Anterior" }).click();
  await pause();
  await expect(page.getByRole("button", { name: "Tocar Halo" })).toHaveAttribute("aria-current", "true");

  // chegando ao fim da fila, o servidor sorteia mais faixas da biblioteca toda (que passa das 100 carregadas)
  const refill = page.waitForResponse((r) => r.url().endsWith("/api/tracks/random") && r.ok());
  await rows.last().getByRole("button", { name: /^Tocar / }).click();
  await pause();
  await refill;
  // a biblioteca toda (126) acaba na fila: as 50 mais antigas já tocadas saem e voltam a poder ser sorteadas
  await expect(page.getByRole("heading", { name: "Fila (126)" })).toBeVisible();
  const refilled = await titles();
  expect(new Set(refilled).size).toBe(refilled.length); // sem repetidas

  // a origem do sorteio vai junto com a fila para o servidor
  await expect
    .poll(async () => (await (await request.get(`${API}/api/queue`, { headers: await authHeaders() })).json()).source, { timeout: 15_000 })
    .not.toBeNull();
});
