import { expect, test } from "@playwright/test";
import { authenticate, openAndScan, seed, openSettings } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("outro dispositivo vê o que está tocando, e o início da música vai para a Atividade", async ({ page, browser }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: /Halo/ }).first().click();
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible({ timeout: 15_000 });

  // "celular": outro contexto = outro armazenamento = outro dispositivo
  const phoneCtx = await browser.newContext();
  await authenticate(phoneCtx);
  const phone = await phoneCtx.newPage();
  await phone.goto("/");
  // O estado fica em memória no servidor e sobrevive ao seed: testes anteriores podem ter deixado
  // dispositivos antigos na lista. O mais recente (primeiro) é o deste teste.
  const region = phone.getByRole("region", { name: "Tocando em outros dispositivos" });
  const other = region.getByRole("listitem").first();
  await expect(other).toContainText("Halo", { timeout: 15_000 });
  await expect(other).toContainText("está tocando");

  // o próprio dispositivo que toca não vê a si mesmo
  await expect(page.getByRole("region", { name: "Tocando em outros dispositivos" })).toBeHidden();

  // pausar aqui reflete lá
  await page.keyboard.press("Space");
  await expect(other).toContainText("pausou", { timeout: 15_000 });

  // "Continuar aqui" carrega a faixa pausada no outro aparelho
  await other.getByRole("button", { name: "Continuar aqui" }).click();
  await expect(phone.getByRole("button", { name: "Tocar", exact: true })).toBeVisible();
  await expect(phone.getByText("Halo").first()).toBeVisible();

  // começar a ouvir foi registrado uma única vez (pausar/retomar não repete)
  await page.keyboard.press("Space");
  await expect(page.getByRole("button", { name: "Pausar" })).toBeVisible();
  await openSettings(page, "Atividade");
  await expect(page.locator("li").getByText("Começou a ouvir")).toHaveCount(1, { timeout: 10_000 });

  await phoneCtx.close();
});
