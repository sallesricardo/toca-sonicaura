---
title: Usuários e permissões
description: Papéis, criação de contas e o que cada um pode fazer.
---

## Papéis

| | Administrador | Usuário |
|---|---|---|
| Ouvir, favoritar, playlists, fila, podcasts (baixar/ouvido) | ✅ | ✅ |
| Letras (se ligadas) | ✅ | ✅ |
| Ver a própria atividade | ✅ | ✅ |
| Trocar a própria senha | ✅ | ✅ |
| Escanear, lixeira, organizar, duplicatas | ✅ | ❌ |
| Exportar playlists | ✅ | ❌ |
| Editar licenças, MusicBrainz | ✅ | ❌ |
| Cadastrar/remover podcasts | ✅ | ❌ |
| Usuários, atividade de todos, estatísticas | ✅ | ❌ |

As permissões internas são `library.manage`, `users.manage`, `audit.manage` e `podcasts.manage`.

## Gerenciando contas

Em **Configurações › Usuários**: criar (senha com no mínimo 8 caracteres), mudar o papel, ativar/desativar, redefinir senha e excluir, com a última atividade de cada um. **Sempre precisa restar um administrador ativo.**

Trocar ou redefinir a senha **revoga todas as sessões e tokens anteriores** daquela conta. Usuários comuns trocam a própria senha informando a atual.

## Cadastro

Com login obrigatório, só a **primeira conta** se cadastra sozinha; as demais são criadas por um admin. `ALLOW_REGISTRATION=true/false` força o cadastro aberto ou fechado.
