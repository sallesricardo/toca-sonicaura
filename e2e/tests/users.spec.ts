import { expect, test } from "@playwright/test";
import { openAdmin, seed } from "../support";

test.beforeEach(async () => {
  await seed();
});

async function signUp(page: import("@playwright/test").Page, name: string) {
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await page.getByRole("button", { name: "Criar conta" }).click();
  await page.getByLabel("Usuário").fill(name);
  await page.getByLabel("Senha").fill("senha12345");
  await page.getByRole("button", { name: "Cadastrar e entrar" }).click();
  await expect(page.getByRole("button", { name: new RegExp(`${name} · Sair`) })).toBeVisible();
}

test("administração de usuários: a primeira conta é admin e gerencia as demais", async ({ page }) => {
  await page.goto("/");
  // sem login não há seção de usuários
  await page.getByRole("button", { name: "Admin", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Administração" }).getByRole("button", { name: "Usuários" })).toHaveCount(0);

  await signUp(page, "chefe");
  await openAdmin(page, "Usuários");
  const list = page.getByRole("list", { name: "Usuários" });
  await expect(list).toContainText("chefe");
  await expect(list).toContainText("você");
  await expect(page.getByLabel("Papel de chefe")).toHaveValue("admin");

  // cria uma usuária comum
  await page.getByLabel("Nome de usuário").fill("maria");
  await page.getByLabel(/^Senha/).fill("outra-senha-1");
  await page.getByRole("button", { name: "Criar usuário" }).click();
  await expect(page.getByText("Usuário “maria” criado.")).toBeVisible();
  const maria = list.getByRole("listitem").filter({ hasText: "maria" });
  await expect(maria.getByLabel("Papel de maria")).toHaveValue("user");

  // a conta própria não pode ser excluída nem desativada, e o último admin não pode ser rebaixado
  const me = list.getByRole("listitem").filter({ hasText: "você" });
  await expect(me.getByRole("button", { name: "Excluir" })).toBeDisabled();
  await expect(me.getByRole("button", { name: "Desativar" })).toBeDisabled();
  await page.getByLabel("Papel de chefe").selectOption("user");
  await expect(page.getByText(/pelo menos um administrador/)).toBeVisible();
  await expect(page.getByLabel("Papel de chefe")).toHaveValue("admin");

  // redefine a senha, desativa, reativa e exclui
  await maria.getByRole("button", { name: "Redefinir senha" }).click();
  await maria.getByLabel("Nova senha de maria").fill("curta");
  await expect(maria.getByRole("button", { name: "Salvar senha" })).toBeDisabled();
  await maria.getByLabel("Nova senha de maria").fill("senha-nova-123");
  await maria.getByRole("button", { name: "Salvar senha" }).click();
  await expect(page.getByText("Senha de “maria” redefinida.")).toBeVisible();

  await maria.getByRole("button", { name: "Desativar" }).click();
  await expect(maria).toContainText("inativo");
  await maria.getByRole("button", { name: "Reativar" }).click();
  await expect(maria).not.toContainText("inativo");

  // promove maria a admin: agora o chefe pode se rebaixar
  await page.getByLabel("Papel de maria").selectOption("admin");
  await expect(page.getByText("Papel de “maria” alterado.")).toBeVisible();
  await page.getByLabel("Papel de chefe").selectOption("user");
  await expect(page.getByText("Papel de “chefe” alterado.")).toBeVisible();
  // ... e a seção some, porque ele deixou de ser administrador
  await expect(page.getByRole("navigation", { name: "Administração" }).getByRole("button", { name: "Usuários" })).toHaveCount(0);

  // as ações aparecem na Atividade (a seção de usuários já não está disponível, mas a Atividade sim)
  await openAdmin(page, "Atividade");
  await expect(page.locator("li").getByText("Usuário criado").first()).toBeVisible();
  await expect(page.locator("li").getByText("Usuário alterado").first()).toBeVisible();
});
