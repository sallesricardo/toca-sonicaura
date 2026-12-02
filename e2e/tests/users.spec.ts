import { expect, test } from "@playwright/test";
import { openSettings, seed, signUpViaScreen } from "../support";

test.beforeEach(async () => {
  await seed();
});

test("administração de usuários: a primeira conta é admin e gerencia as demais", async ({ page }) => {
  await page.goto("/");
  await signUpViaScreen(page, "chefe");
  await openSettings(page, "Usuários");
  const list = page.getByRole("list", { name: "Usuários" });
  await expect(list).toContainText("chefe");
  await expect(list).toContainText("você");
  await expect(list.getByRole("listitem").filter({ hasText: "você" })).toContainText("última atividade em"); // o próprio login
  await expect(page.getByLabel("Papel de chefe")).toHaveValue("admin");

  // cria uma usuária comum
  await page.getByLabel("Nome de usuário").fill("maria");
  await page.getByLabel(/^Senha/).fill("outra-senha-1");
  await page.getByRole("button", { name: "Criar usuário" }).click();
  await expect(page.getByText("Usuário “maria” criado.")).toBeVisible();
  const maria = list.getByRole("listitem").filter({ hasText: "maria" });
  await expect(maria.getByLabel("Papel de maria")).toHaveValue("user");
  await expect(maria).toContainText("sem atividade registrada");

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
  // ... e as seções de administração somem, porque ele deixou de ser administrador
  const nav = page.getByRole("navigation", { name: "Seções de configurações" });
  for (const name of ["Lixeira", "Organizar", "Duplicatas"]) await expect(nav.getByRole("button", { name })).toHaveCount(0);
  await nav.getByRole("button", { name: "Usuários" }).click();
  await expect(page.getByRole("form", { name: "Novo usuário" })).toHaveCount(0); // agora só a própria conta

  // as ações aparecem na Atividade (a seção de usuários já não está disponível, mas a Atividade sim)
  await openSettings(page, "Atividade");
  await expect(page.locator("li").getByText("Usuário criado").first()).toBeVisible();
  await expect(page.locator("li").getByText("Usuário alterado").first()).toBeVisible();
});


test("usuário comum: só a própria conta e a própria atividade", async ({ page }) => {
  await page.goto("/");
  await signUpViaScreen(page, "chefe");
  await openSettings(page, "Duplicatas"); // admin tem as seções de biblioteca
  for (const name of ["Lixeira", "Organizar", "Atividade", "Usuários"]) {
    await expect(page.getByRole("navigation", { name: "Seções de configurações" }).getByRole("button", { name })).toBeVisible();
  }
  await openSettings(page, "Usuários");
  await page.getByLabel("Nome de usuário").fill("maria");
  await page.getByLabel(/^Senha/).fill("senha-da-maria-1");
  await page.getByRole("button", { name: "Criar usuário" }).click();
  await expect(page.getByText("Usuário “maria” criado.")).toBeVisible();

  // entra como maria
  await page.getByRole("button", { name: /chefe · Sair/ }).click();
  await page.getByLabel("Usuário", { exact: true }).fill("maria");
  await page.getByLabel("Senha").fill("senha-da-maria-1");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect(page.getByRole("button", { name: /maria · Sair/ })).toBeVisible();

  await page.getByRole("button", { name: "Configurações", exact: true }).click();
  const nav = page.getByRole("navigation", { name: "Seções de configurações" });
  await expect(nav.getByRole("button")).toHaveText(["Escanear", "Atividade", "Usuários"]);

  // atividade: só a dela (o login dela), nada do que o chefe fez
  await nav.getByRole("button", { name: "Atividade" }).click();
  await expect(page.locator("li").getByText("por maria").first()).toBeVisible();
  await expect(page.getByText("por chefe")).toHaveCount(0);
  await expect(page.getByTestId("retention")).toHaveCount(0);

  // usuários: só a própria conta; troca de senha exige a atual
  await nav.getByRole("button", { name: "Usuários" }).click();
  await expect(page.getByRole("list", { name: "Usuários" })).toHaveCount(0);
  await page.getByLabel("Senha atual").fill("errada-errada");
  await page.getByLabel(/^Nova senha/).fill("outra-senha-99");
  await page.getByRole("button", { name: "Trocar senha" }).click();
  await expect(page.getByText("A senha atual está incorreta.")).toBeVisible();
  await page.getByLabel("Senha atual").fill("senha-da-maria-1");
  await page.getByRole("button", { name: "Trocar senha" }).click();
  await expect(page.getByText("Senha alterada.")).toBeVisible();
  // esta sessão continua valendo (recebeu um cookie novo)
  await page.reload();
  await expect(page.getByRole("button", { name: /maria · Sair/ })).toBeVisible();
});
