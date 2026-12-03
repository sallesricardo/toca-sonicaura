import { expect, test } from "@playwright/test";
import { openAndScan, rowAction, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("MusicBrainz: buscar, aplicar só alguns campos e usar a capa do lançamento", async ({ page }) => {
  await openAndScan(page);
  await rowAction(page, "Halo", "Buscar no MusicBrainz");
  const dialog = page.getByRole("dialog", { name: "Buscar no MusicBrainz" });
  await expect(dialog.getByRole("button", { name: /Halo \(MB\)/ })).toBeVisible();
  await expect(dialog.getByText("O que mudaria")).toBeVisible();

  // tira o título da seleção: só artista, álbum, nº da faixa, gênero e ano são gravados
  await dialog.getByLabel(/Título:/).uncheck();
  await dialog.getByRole("button", { name: "Aplicar campos selecionados" }).click();
  await expect(dialog.getByText("Tags gravadas no arquivo.")).toBeVisible();
  await expect(dialog.getByText("As tags da faixa já estão iguais a essa sugestão.")).toHaveCount(0); // o título ainda difere

  await dialog.getByRole("button", { name: "Usar a capa deste lançamento" }).click();
  await expect(dialog.getByText("Capa do álbum atualizada.")).toBeVisible();
  await dialog.getByRole("button", { name: "Fechar" }).click();

  // a faixa passou a mostrar o novo álbum
  await expect(page.getByText("Álbum MB").filter({ visible: true }).first()).toBeVisible();
  await expect(page.getByText("Artista MB").filter({ visible: true }).first()).toBeVisible();
});

test("MusicBrainz: o item aparece no menu da faixa para o administrador", async ({ page }) => {
  await openAndScan(page);
  await page.getByRole("button", { name: "Ações de Halo" }).first().click();
  await expect(page.getByRole("menuitem", { name: "Buscar no MusicBrainz" })).toBeVisible();
});
