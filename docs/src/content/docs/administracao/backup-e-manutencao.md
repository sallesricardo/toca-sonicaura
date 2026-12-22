---
title: Backup e manutenção
description: O que guardar, como atualizar e como restaurar.
---

## O que copiar

| O quê | Onde (padrão) | Observação |
|---|---|---|
| Banco | `data/catalog.db` ou seu PostgreSQL | Use `pg_dump` no PostgreSQL. |
| Chave secreta | `data/secret_key` | Sem ela, todos precisam entrar de novo. |
| Capas | `data/covers` | Pode ser regerada pelo scan, exceto capas trocadas à mão. |
| Podcasts | `data/podcasts` | Opcional: expiram e rebaixam. |
| Músicas | `MUSIC_DIR` | O que realmente importa. |
| Lixeira | `TRASH_DIR` | Se houver algo que queira recuperar. |

Feche o app (ou use o backup nativo do banco) ao copiar o SQLite.

## Atualizar

1. Faça o backup.
2. Atualize o código (ou `docker compose up --build`).
3. Rode `alembic upgrade head`.

## Trocar de SQLite para PostgreSQL

Aponte `DATABASE_URL` para o novo banco (`postgresql+psycopg://usuario:senha@host:5432/banco`) e rode `alembic upgrade head`. O catálogo pode ser recriado com um novo scan; usuários, playlists e favoritas precisam ser recriados (não há migração de dados automática entre bancos).

## Rotina automática

Ao iniciar e a cada 24 h o app aplica a retenção do log. Uma thread por minuto cuida dos podcasts (checagem, downloads e remoção dos vencidos).
