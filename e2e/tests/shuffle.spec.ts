import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { authHeaders, openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed(120); // 126 faixas: a lista na tela só carrega 100 por página
});

async function prepare(page: import("@playwright/test").Page) {
  await openAndScan(page);
  await page.getByLabel("Ordenar por").selectOption("titulo");
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  const rows = page.getByRole("list").locator("li").filter({ has: page.getByRole("button", { name: /^Tocar / }) });
  const titles = () => rows.evaluateAll((els) => els.map((e) => e.querySelector("button[aria-label^='Tocar ']")!.getAttribute("aria-label")!.replace("Tocar ", "")));
  return { rows, titles };
}

test("aleatório sem reprodução ativa: fila nova com 31 faixas, a primeira pronta para tocar", async ({ page, request }) => {
  const { rows, titles } = await prepare(page);
  await page.getByRole("button", { name: "Pausar" }).click(); // as faixas do teste são curtas: pausa antes de ligar
  await page.getByRole("button", { name: "Ordem aleatória" }).click();
  await expect(page.getByRole("button", { name: "Ordem aleatória" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Fila", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Fila (31)" })).toBeVisible();
  const queue = await titles();
  expect(new Set(queue).size).toBe(31); // sem repetidas
  expect([...queue].sort()).not.toEqual(queue); // e não está na ordem da lista
  await expect(rows.first().getByRole("button", { name: /^Tocar / })).toHaveAttribute("aria-current", "true");
  await expect(page.getByRole("button", { name: "Pausar" })).toHaveCount(0); // pronta, mas não toca sozinha

  // tocar começa pela primeira da fila; "próxima" e "anterior" seguem a ordem real
  await page.getByRole("button", { name: "Tocar", exact: true }).click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: "Pausar" }).click();
  await page.getByRole("button", { name: "Próxima" }).click();
  await page.getByRole("button", { name: "Pausar" }).click({ timeout: 5_000 }).catch(() => {});
  await expect(page.getByRole("button", { name: `Tocar ${queue[1]}` })).toHaveAttribute("aria-current", "true");
  await page.getByRole("button", { name: "Anterior" }).click();
  await page.getByRole("button", { name: "Pausar" }).click({ timeout: 5_000 }).catch(() => {});
  await expect(page.getByRole("button", { name: `Tocar ${queue[0]}` })).toHaveAttribute("aria-current", "true");

  // chegando ao fim, o servidor sorteia mais 20 por vez (aqui duas levas, até passar de 30 a seguir)
  await rows.last().getByRole("button", { name: /^Tocar / }).click();
  await page.getByRole("button", { name: "Pausar" }).click({ timeout: 5_000 }).catch(() => {});
  await expect(page.getByRole("heading", { name: "Fila (71)" })).toBeVisible();
  const refilled = await titles();
  expect(new Set(refilled).size).toBe(refilled.length);

  // a origem do sorteio vai junto com a fila para o servidor
  await expect
    .poll(async () => (await (await request.get(`${API}/api/queue`, { headers: await authHeaders() })).json()).source, { timeout: 15_000 })
    .not.toBeNull();
});

test("aleatório com reprodução ativa: embaralha a fila e a faixa que toca continua no topo", async ({ page }) => {
  const { titles } = await prepare(page);
  await page.getByRole("button", { name: "Ordem aleatória" }).click(); // ainda tocando
  await page.getByRole("button", { name: "Fila", exact: true }).click();
  const queue = await titles();
  expect(queue[0]).toBe("Halo");
  expect([...queue].sort()).not.toEqual(queue);
});

test("clicar numa faixa com o aleatório ligado desliga o aleatório e a fila passa a ser as faixas seguintes", async ({ page }) => {
  const { titles } = await prepare(page);
  await page.getByRole("button", { name: "Ordem aleatória" }).click();
  await expect(page.getByRole("button", { name: "Ordem aleatória" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  const boxes = page.locator("button[aria-label^='Ações de ']");
  await expect(boxes.nth(8)).toBeVisible();
  const library = await boxes.evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")!.replace("Ações de ", "")));
  const pick = library[3];
  await page.getByRole("button", { name: new RegExp(`^(▶ |\\d+ )${pick} `) }).first().click();
  await expect(page.getByRole("button", { name: "Ordem aleatória" })).toHaveAttribute("aria-pressed", "false");

  await page.getByRole("button", { name: "Fila", exact: true }).click();
  const queue = await titles();
  expect(queue[0]).toBe(pick);
  expect(queue.slice(0, 6)).toEqual(library.slice(3, 9)); // as seguintes, na ordem da lista
});
