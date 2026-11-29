import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("player: atalhos de teclado, fila, aleatório e repetir", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  await page.keyboard.press("Space");
  await expect(page.getByRole("button", { name: "Tocar", exact: true })).toBeVisible();
  await page.keyboard.press("Space");
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible();

  const audio = page.locator("audio");
  const t0 = await audio.evaluate((a: HTMLAudioElement) => a.currentTime);
  await page.keyboard.press("Shift+ArrowRight"); // +30 s
  const t1 = await audio.evaluate((a: HTMLAudioElement) => a.currentTime);
  expect(t1).toBeGreaterThan(t0 + 20);

  await page.keyboard.press("n");
  await expect(page.getByRole("button", { name: "Fila de reprodução" })).toContainText("6");

  await page.keyboard.press("q");
  await expect(page.getByRole("region", { name: "Fila de reprodução" })).toBeVisible();
  await page.keyboard.press("q");
  await expect(page.getByRole("region", { name: "Fila de reprodução" })).toBeHidden();

  await page.keyboard.press("?");
  await expect(page.getByRole("heading", { name: "Atalhos de teclado" })).toBeVisible();
  await page.keyboard.press("Escape");

  await page.keyboard.press("s");
  await expect(page.getByRole("button", { name: "Ordem aleatória" })).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("r");
  await page.keyboard.press("r");
  await expect(page.getByRole("button", { name: /Repetir: uma/ })).toBeVisible();

  // "/" foca a busca e, digitando nela, os atalhos ficam desligados
  await page.keyboard.press("/");
  const search = page.getByLabel("Buscar", { exact: true });
  await expect(search).toBeFocused();
  await page.keyboard.type("m s");
  await expect(search).toHaveValue("m s");
});

test("título da página mostra a faixa e, ao terminar, a próxima toca sozinha", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });
  await expect(page).toHaveTitle(/Halo — .+ · Toca SonicAura/);
  const first = await page.title();

  // pula para o fim da faixa: o "ended" deve carregar e tocar a próxima na hora
  const audio = page.locator("audio");
  await audio.evaluate((a: HTMLAudioElement) => {
    a.currentTime = Math.max(a.duration - 0.3, 0);
  });
  await expect.poll(() => page.title(), { timeout: 15_000 }).not.toBe(first);
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible();
  expect(await audio.evaluate((a: HTMLAudioElement) => a.paused)).toBe(false);
});
