# SKILL.md — Definições do Projeto: Toca SonicAura

Este arquivo reúne as definições técnicas e regras de consenso do projeto, servindo como referência para desenvolvimento e manutenção.

---

## 1. Identidade do Projeto

- **Nome:** Toca SonicAura
- **Slug sugerido:** `toca-sonicaura` (ou `sonicaura`)
- **Propósito:** Aplicação web para gerenciar e ouvir músicas armazenadas em um diretório local.
- **Significado do nome:** "Toca" remete ao ato de tocar/reproduzir; "SonicAura" remete ao som (sonic) e ao ambiente/abrigo (aura) onde a coleção vive.
- **Usuário alvo:** Pessoas com bibliotecas de música locais que querem uma interface web para navegar, editar metadados, organizar e tocar faixas.

---

## 2. Regras Arquiteturais (não negociáveis)

1. **Banco abstrato desde o primeiro dia.** Todo acesso ao banco deve ser feito via SQLAlchemy ORM. Nunca usar SQL cru. Isso permite trocar de SQLite para PostgreSQL apenas alterando `DATABASE_URL` e rodando `alembic upgrade head`.
2. **Nunca apagar arquivos diretamente.** Exclusões sempre movem para a lixeira intermediária (`.trash/`) com registro do caminho original. Exclusão permanente só via endpoint dedicado.
3. **Metadados gravam nos arquivos.** Edição de metadados não salva só no banco; grava as tags de volta no arquivo de áudio (via `mutagen`).
4. **Caminhos relativos no banco.** Salvar `caminho_arquivo` relativo ao `MUSIC_DIR` configurado, para facilitar se a biblioteca for movida.
5. **Detecção de duplicidade em camadas.** Sempre verificar: nome+tamanho → hash parcial → hash completo → fingerprint acústico.
6. **Preview antes de executar.** Operações de organização em massa devem ter suporte a `dry_run=true`.
7. **Configuração via variáveis de ambiente.** `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, `PORT` devem vir de `.env`.

---

## 3. Stack Tecnológica

| Camada | Tecnologia | Observação |
|--------|------------|------------|
| Backend | FastAPI (Python) | API REST |
| ORM | SQLAlchemy 2.0 | Modelos abstratos |
| Migrações | Alembic | Versionamento de esquema |
| Banco inicial | SQLite | `sqlite:///./data/catalog.db` |
| Banco futuro | PostgreSQL | Troca apenas na `DATABASE_URL` |
| Metadados de áudio | mutagen | Leitura/gravação de tags |
| Fingerprint | pyacoustid / chromaprint | Detecção acústica |
| Streaming | HTTP `Range` | Suporte a *seek* no player |
| Frontend | HTML/CSS/JS (vanilla) | Player `<audio>` nativo |
| Container | Docker + Docker Compose | Deploy simples |

---

## 4. Convenções de Nomenclatura

- **Tabelas:** snake_case no plural (`artists`, `albums`, `tracks`, `playlists`, `trashed_items`).
- **Colunas:** snake_case (`caminho_arquivo`, `duplicate_of_id`, `duplicate_method`, `trashed_at`).
- **Endpoints:** `/api/{recurso}` (ex: `/api/tracks`, `/api/trash`).
- **Variáveis de ambiente:** `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, `PORT`.
- **Diretório de lixeira:** padrão `./trash/` (configurável via `TRASH_DIR`).

---

## 5. Estados de Duplicidade

Campos na tabela `tracks`:

- `file_hash`: SHA-256 completo do arquivo.
- `partial_hash`: SHA-256 de partes do arquivo (início + fim).
- `fingerprint`: chromaprint do áudio.
- `duplicate_of_id`: FK para o track original (self-relation).
- `duplicate_method`: `filename` \| `size` \| `partial_hash` \| `full_hash` \| `fingerprint`.
- `duplicate_confidence`: 0.0 a 1.0.

---

## 6. Estados de Lixeira (Trash)

Campos na tabela `trashed_items` (ou colunas em `tracks`):

- `trashed_at`: timestamp da exclusão.
- `trashed_original_path`: caminho original no disco antes de mover.
- Caminho no disco: `<TRASH_DIR>/<timestamp>_<nome_original>`.

Ações disponíveis:
- `DELETE /api/tracks/:id` → move para lixeira.
- `GET /api/trash` → listar restauráveis.
- `POST /api/trash/:id/restore` → restaura para caminho original (ou pede novo caminho).
- `DELETE /api/trash/:id` → exclusão permanente do disco e banco.

---

## 7. Organização de Arquivos

Regra de nomeação sugerida (configurável):

```
{Artista}/{Álbum}/{Número} - {Título}.{extensão}
```

Exemplo:
```
Pink Floyd/The Dark Side of the Moon/01 - Speak to Me.mp3
```

Fluxo:
1. `POST /api/organize?dry_run=true` → preview de movimentos.
2. `POST /api/organize` → executa movimentos, atualiza `caminho_arquivo` no banco.

---

## 8. Sugestão de Metadados

Ao importar/editar, o backend deve sugerir:
- Artistas já cadastrados com nomes similares.
- Álbuns já cadastrados para esse artista.
- Metadados de duplicatas já salvas (se detectada duplicidade).

---

## 9. Comandos Úteis

```bash
# Iniciar com Docker
docker compose up --build

# Rodar migrações (local)
alembic upgrade head

# Criar nova migração (local)
alembic revision --autogenerate -m "descricao"

# Acessar shell do container (se usando Docker)
docker compose exec backend bash
```

---

## 10. Critérios de Aceitação (MVP)

- [ ] Rodar com `docker compose up` usando SQLite por padrão.
- [ ] Adicionar pasta de músicas e ver listagem no navegador.
- [ ] Ouvir música pelo player web (play/pause/volume/progresso/seek).
- [ ] Detectar duplicado por hash parcial.
- [ ] Editar metadados e gravar tags no arquivo de áudio.
- [ ] Mover arquivo para lixeira e restaurar.
- [ ] Trocar `DATABASE_URL` para PostgreSQL e rodar migrações sem alterar código Python.

---
