import { expect, test } from "@playwright/test";
import { openAndScan, rowAction, seed } from "../support";

test("lista de faixas: só favoritar e o menu de três pontinhos; o menu fecha com Esc e clique fora", async ({ page }) => {
  await seed();
  await openAndScan(page);
  const row = page.getByRole("listitem").filter({ hasText: "Halo" }).first();
  // na linha ficam apenas o favoritar e o menu
  await expect(row.getByRole("button", { name: /Ações de Halo/ })).toBeVisible();
  await expect(row.getByRole("button", { name: /fila|playlist|Editar|lixeira/i })).toHaveCount(0);

  const trigger = row.getByRole("button", { name: "Ações de Halo" });
  await trigger.click();
  const menu = page.getByRole("menu", { name: "Ações de Halo" });
  await expect(menu.getByRole("menuitem")).toHaveText(["Adicionar à fila", "Adicionar à playlist", "Editar metadados", "Informações", "Letra", "Buscar no MusicBrainz", "Licença e origem", "Mover para a lixeira"]);
  await expect(trigger).toHaveAttribute("aria-expanded", "true");
  await expect(menu.getByRole("menuitem").first()).toBeFocused();

  // teclado: seta para baixo anda; Esc fecha e devolve o foco ao botão
  await page.keyboard.press("ArrowDown");
  await expect(menu.getByRole("menuitem").nth(1)).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toHaveCount(0);
  await expect(trigger).toBeFocused();

  // clique fora fecha
  await trigger.click();
  await expect(menu).toBeVisible();
  await page.getByRole("heading", { name: /Toca/ }).click();
  await expect(menu).toHaveCount(0);

  // escolher um item executa a ação e fecha o menu
  await trigger.click();
  await menu.getByRole("menuitem", { name: "Adicionar à fila" }).click();
  await expect(menu).toHaveCount(0);
});

test("menu: Informações mostra o que se sabe do arquivo", async ({ page }) => {
  await seed();
  await openAndScan(page);
  await rowAction(page, "Halo", "Informações");
  const dialog = page.getByRole("dialog", { name: "Informações do arquivo" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("heading", { name: "Etiquetas" })).toBeVisible();
  await expect(dialog.getByRole("heading", { name: "No disco agora" })).toBeVisible();
  await expect(dialog.getByText("Halo", { exact: true }).first()).toBeVisible();
  await expect(dialog.getByText(/\.mp3$/).first()).toBeVisible(); // nome do arquivo
  await expect(dialog.getByText("Existe")).toBeVisible();
  await expect(dialog.getByText("O arquivo não está mais no disco")).toHaveCount(0); // caminho relativo resolvido em MUSIC_DIR
  await expect(dialog.getByText("Vezes que começou a tocar")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
});
