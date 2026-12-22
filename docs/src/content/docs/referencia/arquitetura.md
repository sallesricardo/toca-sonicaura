---
title: Arquitetura
description: Camadas, modelo de dados e decisões técnicas.
---

## Visão em camadas

```
Frontend SPA (Next.js 16 / React 19 / TypeScript / Tailwind 4)
        │  REST + HTTP Range (via proxy /api/*)
FastAPI
 ├─ routes   → HTTP, permissão e auditoria
 ├─ services → regras de negócio (erros = DomainError → 422/409/404/503)
 ├─ models   → SQLAlchemy 2.0 ──> SQLite | PostgreSQL 16 (Alembic)
 ├─ mutagen / chromaprint / ffmpeg
 └─ sistema de arquivos: músicas, lixeira, capas, podcasts, exportações
```

## Decisões

| Decisão | Motivo |
|---|---|
| Banco abstrato (SQLAlchemy + Alembic) | Começa em SQLite sem configurar nada e migra para PostgreSQL trocando `DATABASE_URL`. |
| Sem SQL cru | Portabilidade entre bancos. |
| Streaming com `Range` | Seek no player e economia de banda. |
| Scan incremental em background | Não bloqueia a API; compara `mtime` e tamanho. |
| `mutagen` para tags | Padrão do ecossistema Python (ID3, Vorbis, MP4, FLAC). |
| Fingerprint com Chromaprint | Identifica faixas iguais com tags ou formatos diferentes. |
| Lixeira intermediária com `shutil.move` | Funciona entre discos e nunca apaga de imediato. |
| Coluna `busca` normalizada | Busca sem acentos como `LIKE` no banco. |
| Fila e favoritas no servidor | Por usuário e sincronizadas entre dispositivos. |

## Entidades principais

`tracks` (com `kind` = `music` ou `podcast`), `artists`, `albums`, `users`, `playlists` e entradas, `favorites`, `user_queues`, `track_plays`, `audit_log`, `trashed_items`, `duplicate` groups, `licenses`, `track_lyrics`, `scan_runs`, `podcasts`, `podcast_episodes` e `episode_listens`.

## Processos em segundo plano

Scan, detecção de duplicatas, ações em massa, exportação de playlists (um job por vez, em memória) e o agendador de podcasts (uma thread, uma rodada por minuto). Por manterem estado em memória, rode **um worker**.
