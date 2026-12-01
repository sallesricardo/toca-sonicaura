import { expect, test } from "@playwright/test";
import { openSettings, seed, signUpViaScreen } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("atividade: admin exporta o log e verifica a limpeza de registros antigos", async ({ page }) => {
  await page.goto("/");
  await signUpViaScreen(page, "chefe");
  await openSettings(page, "Atividade");

  const panel = page.getByTestId("retention");
  await panel.locator("summary").click();
  await expect(panel).toContainText("Apagamento automático");

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    panel.getByRole("button", { name: "Exportar CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^atividade-.*\.csv$/);

  // nada é tão antigo assim: a verificação conta zero e não oferece apagar
  await panel.getByLabel("Dias").fill("3650");
  await panel.getByRole("button", { name: "Verificar" }).click();
  await expect(panel).toContainText("0 registro(s) seriam apagados.");
  await expect(panel.getByRole("button", { name: "Apagar definitivamente" })).toHaveCount(0);
});
