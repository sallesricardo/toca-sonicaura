import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("navega por artistas, álbuns e faixas, com filtros e busca sem acentos", async ({ page }) => {
  await openAndScan(page);

  await page.getByRole("button", { name: "Artistas" }).first().click();
  await expect(page.getByText("3 resultado(s)")).toBeVisible();
  await page.getByRole("button", { name: /The Beatles/ }).click();
  await expect(page.getByText("Artista: The Beatles")).toBeVisible();
  await expect(page.getByText("3 resultado(s)")).toBeVisible(); // 3 álbuns
  await page.getByRole("button", { name: "Abrir álbum Help" }).click();
  await expect(page.getByText("Álbum: Help")).toBeVisible();
  await expect(page.getByText("1 resultado(s)")).toBeVisible();
  await page.getByRole("button", { name: "Limpar filtros" }).click();
  await expect(page.getByText("6 resultado(s)")).toBeVisible();

  await page.getByLabel("Gênero").selectOption("Pop");
  await expect(page.getByText("2 resultado(s)")).toBeVisible();
  await page.getByLabel("Gênero").selectOption("");

  const search = page.getByLabel("Buscar", { exact: true });
  await search.fill("beyonce"); // sem acento encontra "Beyoncé"
  await expect(page.getByText("2 resultado(s)")).toBeVisible();
  await search.fill("");
  await expect(page.getByText("6 resultado(s)")).toBeVisible();
});

test("em tela de celular não há rolagem horizontal e a fila continua acessível", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 });
  await openAndScan(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(2);
  await expect(page.getByRole("button", { name: "Fila de reprodução" })).toBeVisible();
});
