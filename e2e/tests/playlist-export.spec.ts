import * as fs from "node:fs";
import * as path from "node:path";
import { expect, test } from "@playwright/test";
import { workDir } from "../env";
import { openAndScan, rowAction, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("playlist: mostra duração e tamanho total e exporta os arquivos para uma pasta", async ({ page }) => {
  await openAndScan(page);

  await rowAction(page, "Halo", "Adicionar à playlist");
  const add = page.getByRole("dialog", { name: "Adicionar à playlist" });
  await add.getByLabel("Nome da nova playlist").fill("Pendrive");
  await add.getByRole("button", { name: "Criar e adicionar" }).click();
  await rowAction(page, "Roxanne", "Adicionar à playlist");
  await page.getByRole("dialog", { name: "Adicionar à playlist" }).getByRole("button", { name: /Pendrive/ }).click();

  await page.getByRole("button", { name: "Playlists", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Pendrive 2 faixa\(s\) · \d+ min · [\d.]+ (KB|MB)/ })).toBeVisible();
  await page.getByRole("button", { name: /^Pendrive/ }).click();
  await expect(page.getByTestId("playlist-totals")).toHaveText(/2 faixa\(s\) · \d+ min · [\d.]+ (KB|MB)/);

  await page.getByRole("button", { name: "Exportar…" }).click();
  const dialog = page.getByRole("dialog", { name: /Exportar/ });
  await expect(dialog.getByText(/Pasta de exportação:/)).toBeVisible();
  await dialog.getByLabel("Subpasta de destino").fill("meu-pendrive");
  await dialog.getByRole("button", { name: "Exportar", exact: true }).click();
  await expect(dialog.getByRole("status")).toContainText("Exportação concluída.", { timeout: 20_000 });
  await expect(dialog.getByRole("status")).toContainText("2 copiada(s)");

  const dest = path.join(workDir, "export", "meu-pendrive");
  const files = fs.readdirSync(dest).sort();
  expect(files).toHaveLength(3);
  expect(files[0]).toMatch(/^01 - .*Halo.*\.mp3$/);
  expect(files[1]).toMatch(/^02 - .*Roxanne.*\.mp3$/);
  expect(files[2]).toBe("Pendrive.m3u8");
  expect(fs.statSync(path.join(dest, files[0])).size).toBeGreaterThan(1000);

  // exportar de novo só pula o que já está lá
  await dialog.getByRole("button", { name: "Fechar" }).click();
  await page.getByRole("button", { name: "Exportar…" }).click();
  await page.getByRole("dialog", { name: /Exportar/ }).getByLabel("Subpasta de destino").fill("meu-pendrive");
  await page.getByRole("dialog", { name: /Exportar/ }).getByRole("button", { name: "Exportar", exact: true }).click();
  await expect(page.getByRole("dialog", { name: /Exportar/ }).getByRole("status")).toContainText("0 copiada(s)", { timeout: 20_000 });
  await expect(page.getByRole("dialog", { name: /Exportar/ }).getByRole("status")).toContainText("2 já estava(m) lá");

  // um caminho fora da pasta de exportação é recusado
  await page.getByRole("dialog", { name: /Exportar/ }).getByRole("button", { name: "Fechar" }).click();
  await page.getByRole("button", { name: "Exportar…" }).click();
  const again = page.getByRole("dialog", { name: /Exportar/ });
  await again.getByLabel("Subpasta de destino").fill("../fora");
  await again.getByRole("button", { name: "Exportar", exact: true }).click();
  await expect(again.getByRole("alert")).toContainText("Subpasta inválida");
});
