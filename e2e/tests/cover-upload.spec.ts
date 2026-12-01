import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

// PNG 1x1 vermelho
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==",
  "base64",
);

test("capa: escolher pela interface, aparecer e remover", async ({ page }) => {
  await seed();
  await openAndScan(page);
  await page.getByLabel("Buscar", { exact: true }).fill("hey jude");
  await expect(page.getByText("1 resultado(s)")).toBeVisible();
  await page.getByRole("button", { name: /Editar metadados de Hey Jude/ }).click();
  const dialog = page.getByRole("dialog");

  await dialog.getByLabel("Arquivo da capa").setInputFiles({ name: "capa.png", mimeType: "image/png", buffer: PNG });
  await expect(dialog.getByRole("button", { name: "Trocar capa" })).toBeVisible();
  await expect(dialog.locator("img")).toBeVisible();
  await expect.poll(() => dialog.locator("img").evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);

  // arquivo que não é imagem é recusado com mensagem
  await dialog.getByLabel("Arquivo da capa").setInputFiles({ name: "x.png", mimeType: "image/png", buffer: Buffer.from("não sou imagem") });
  await expect(dialog.getByText("Use uma imagem JPEG, PNG ou WebP.")).toBeVisible();

  await dialog.getByRole("button", { name: "Remover capa" }).click();
  await expect(dialog.getByRole("button", { name: "Escolher capa" })).toBeVisible();
  await expect(dialog.locator("img")).toHaveCount(0);
});
