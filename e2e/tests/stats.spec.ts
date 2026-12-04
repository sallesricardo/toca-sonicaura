import { expect, test } from "@playwright/test";
import { openAndScan, openSettings, seed } from "../support";

test("estatísticas (admin): números da biblioteca, do disco e das tabelas do banco", async ({ page }) => {
  await seed();
  await openAndScan(page); // a primeira conta é admin
  await openSettings(page, "Estatísticas");

  const biblioteca = page.getByRole("region", { name: "Biblioteca" });
  await expect(biblioteca.getByText("Arquivos de música")).toBeVisible();
  await expect(biblioteca.locator("dt:has-text('Arquivos de música') + dd")).toHaveText("6");
  await expect(biblioteca.locator("dt:has-text('Espaço ocupado') + dd")).not.toHaveText("–");

  const banco = page.getByRole("region", { name: /^Banco de dados/ });
  await expect(banco.getByText("tracks", { exact: true })).toBeVisible();
  await expect(banco.getByText("user_queues", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Formatos de arquivo" })).toBeVisible();

  // "Atualizar" busca de novo e o URL guarda a seção
  const again = page.waitForResponse((r) => r.url().includes("/api/admin/stats") && r.ok());
  await page.getByRole("button", { name: "Atualizar" }).click();
  await again;
  await expect(page).toHaveURL(/secao=stats/);
});
