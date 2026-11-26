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
3. **Mover com `shutil.move`.** Nunca utilizar `os.rename` para operações entre lixeira e pastas de música, garantindo suporte a volumes ou partições de disco diferentes (`EXDEV`).
4. **Metadados gravam nos arquivos.** Edição de metadados não salva só no banco; grava as tags de volta no arquivo de áudio (via `mutagen`).
5. **Caminhos relativos no banco.** Salvar `caminho_arquivo` relativo ao `MUSIC_DIR` configurado, facilitando a portabilidade caso o diretório raiz seja alterado.
6. **Detecção de duplicidade em camadas.** Sempre verificar: nome+tamanho → hash parcial → hash completo → fingerprint acústico.
7. **Fingerprint acústico sem limite curto.** Armazenar o campo `fingerprint` como `Text` no banco, visto que vetores Chromaprint codificados excedem strings curtas.
8. **Sanitização obrigatória de caminhos.** Toda criação ou renomeação automática de pastas e arquivos deve sanitizar caracteres especiais (`/`, `\`, `:`, `*`, `?`, `"`, `<`, `>`, `|`) para compatibilidade com o sistema de arquivos.
9. **Preview antes de executar.** Operações de organização em massa devem ter suporte obrigatório a `dry_run=true` com validação de colisões.
10. **Cache de capas em disco.** Capas embutidas devem ser extraídas durante a indexação e servidas a partir de cache (`COVERS_DIR`), preservando I/O.
11. **Configuração via variáveis de ambiente.** `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, `COVERS_DIR`, `PORT` devem vir de `.env`.
12. **Autenticação JWT.** Autenticação via usuário/senha com tokens Bearer JWT. Registros detalhados de login e ações deixados para a fase de auditoria final.
13. **Fallback padrão para arquivos sem tags.** Arquivos sem tags ID3/metadados assumem o nome limpo do arquivo como título, e recebem artista e álbum associados a "Artista Desconhecido" e "Álbum Desconhecido".

---

## 3. Stack Tecnológica

| Camada | Tecnologia | Observação |
|--------|------------|------------|
| Backend | FastAPI (Python 3.11+) | API REST assíncrona |
| ORM | SQLAlchemy 2.0 | Modelos abstratos e tipados (`Mapped`) |
| Migrações | Alembic | Versionamento do esquema |
| Banco inicial | SQLite | `sqlite:///./data/catalog.db` |
| Banco futuro | PostgreSQL | Alternância transparente via `DATABASE_URL` |
| Metadados de áudio | mutagen | Leitura e gravação de tags |
| Fingerprint | pyacoustid / chromaprint | Identificação acústica |
| Streaming | HTTP `Range` | Suporte a *seek* no player nativo |
| Frontend | Next.js (React / TypeScript) | SPA consumindo API REST com CORS habilitado |
| Container | Docker + Docker Compose | Ambientes reproduzíveis |

---

## 4. Convenções de Nomenclatura e Banco de Dados

- **Tabelas:** snake_case no plural (`artists`, `albums`, `tracks`, `trashed_items`).
- **Colunas:** snake_case (`caminho_arquivo`, `duplicate_of_id`, `duplicate_method`, `trashed_at`).
- **Endpoints:** `/api/{recurso}` (ex: `/api/tracks`, `/api/scan`, `/api/trash`).
- **Variáveis de ambiente:** `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, `COVERS_DIR`, `PORT`, `DEBUG`.

---

## 5. Estados de Duplicidade

Campos na tabela `tracks`:

- `file_hash`: SHA-256 completo do arquivo.
- `partial_hash`: SHA-256 de partes do arquivo (início + fim).
- `fingerprint`: chromaprint do áudio (armazenado como `Text`).
- `duplicate_of_id`: FK para a track original (self-relation).
- `duplicate_method`: `filename_size` \| `partial_hash` \| `hash` \| `fingerprint`.
- `duplicate_confidence`: 0.0 a 1.0.
- `is_duplicate_resolved`: booleano indicando validação pelo usuário.

Heurística padrão: faixas com maior fidelidade (FLAC > MP3 320kbps > MP3 128kbps) e mais metadados são sugeridas como faixas originais.

---

## 6. Estados de Lixeira (Trash)

- Na tabela `tracks`, a lixeira é representada unicamente pelo campo booleano `is_deleted` (padrão `False`, indexado).
- A tabela `trashed_items` atua como **auditoria**, armazenando o histórico de movimentação (`track_id`, `caminho_original`, `caminho_trash`, `acao`, `data_exclusao`, `data_restauracao`).
- Exclusões de faixas acionam `DELETE /api/tracks/:id`, que move o arquivo físico para `<TRASH_DIR>/<timestamp>_<nome_original>` usando `shutil.move`, seta `is_deleted = True` em `tracks` e insere o registro na tabela de auditoria `trashed_items`.
- A restauração (`POST /api/trash/:id/restore`) recria pastas pai se necessário, move o arquivo de volta ao `caminho_original`, seta `is_deleted = False` em `tracks` e atualiza a auditoria com a data de restauração.
- A exclusão permanente (`DELETE /api/trash/:id`) deleta o arquivo físico do disco e remove o registro do banco.

---

## 7. Organização de Arquivos

Regra padrão configurável:

```
{Artista}/{Álbum}/{Número} - {Título}.{extensão}
```

Exemplo:
```
Pink Floyd/The Dark Side of the Moon/01 - Speak to Me.mp3
```

Fluxo obrigatório:
1. `POST /api/organize?dry_run=true` → lista preview detalhado de movimentos e alerta conflitos de nomes.
2. `POST /api/organize?dry_run=false` → executa movimentações físicas e atualiza o banco em bloco.

---

## 8. Comandos Úteis

```bash
# Iniciar com Docker
docker compose up --build

# Rodar migrações (local)
alembic upgrade head

# Criar nova migração (local)
alembic revision --autogenerate -m "descricao"

# Iniciar servidor local
uvicorn app.main:app --reload
```
