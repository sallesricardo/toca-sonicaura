import { expect, test } from "@playwright/test";
import { API } from "../support-api";
import { openAndScan, seed, authHeaders } from "../support";

test.beforeEach(async () => {
  await seed();
});

const KEY = "sonicaura:queue:v1";

test("a fila volta pausada, na posição certa, e descarta faixas que saíram da biblioteca", async ({ page, request }) => {
  await openAndScan(page);
  await page.getByLabel("Ordenar por").selectOption("titulo");
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await page.keyboard.press("n"); // Hey Jude (30 s)
  await page.keyboard.press("s");
  await page.keyboard.press("r");
  await page.locator("audio").evaluate((a: HTMLAudioElement) => (a.currentTime = 12));

  // o salvamento periódico acontece a cada 3 s enquanto toca
  await expect
    .poll(async () => JSON.parse((await page.evaluate((k) => localStorage.getItem(k), KEY)) ?? "{}").position, { timeout: 10_000 })
    .toBeGreaterThanOrEqual(12);
  const saved = JSON.parse((await page.evaluate((k) => localStorage.getItem(k), KEY))!);
  expect(saved).toMatchObject({ shuffle: true, repeat: "all" });
  expect(saved.ids).toHaveLength(6);

  await page.reload();
  await expect(page.getByRole("button", { name: "Tocar", exact: true })).toBeVisible(); // abre pausada
  await expect(page.getByRole("button", { name: "Fila de reprodução" })).toContainText("6");
  await expect(page.getByRole("button", { name: "Ordem aleatória" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: /Repetir: fila/ })).toBeVisible();
  await expect
    .poll(() => page.locator("audio").evaluate((a: HTMLAudioElement) => a.currentTime))
    .toBeGreaterThanOrEqual(12);
  expect(await page.locator("audio").evaluate((a: HTMLAudioElement) => a.paused)).toBe(true);

  await page.getByRole("button", { name: "Tocar", exact: true }).click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible();
  expect(await page.locator("audio").evaluate((a: HTMLAudioElement) => a.currentTime)).toBeGreaterThanOrEqual(12);

  // a faixa atual vai para a lixeira por fora do app: ao reabrir, a fila descarta e segue adiante
  await page.getByRole("button", { name: "Pausar" }).click();
  const current = saved.ids[saved.index];
  expect((await request.delete(`${API}/api/tracks/${current}`, { headers: await authHeaders() })).ok()).toBe(true);
  await page.reload();
  await expect(page.getByRole("button", { name: "Fila de reprodução" })).toContainText("5");
  await expect(page.getByRole("button", { name: "Tocar", exact: true })).toBeVisible();
});
