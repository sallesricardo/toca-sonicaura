# Planejamento — Toca SonicAura

**Objetivo:** Aplicação web **Toca SonicAura** para gerenciar e ouvir músicas armazenadas em um diretório local, com suporte a editar metadados, detectar duplicatas, organizar arquivos automaticamente e usar lixeira intermediária.

---

## 1. Visão do Produto

O usuário aponta o aplicativo para uma pasta de músicas (ex: `/home/ricardo/Musicas`). O sistema:

1. Escaneia a pasta e indexa os arquivos em um banco de dados.
2. Extrai e edita metadados (artista, álbum, título, gênero, ano, capa).
3. Detecta músicas duplicadas por nome, tamanho, hash e fingerprint acústico.
4. Permite reproduzir as músicas pelo navegador (player `<audio>` com suporte a *seek*).
5. Organiza os arquivos no disco com base nos metadados.
6. Move exclusões para uma lixeira intermediária antes de apagar definitivamente.
7. Armazena tudo no banco para sugerir metadados já salvos em importações futuras.

---

## 2. Decisões Arquiteturais

| Decisão | Justificativa |
|---------|---------------|
| **Banco abstrato desde o início** | SQLAlchemy + Alembic. Começa com SQLite (arquivo único, zero config). Troca para PostgreSQL apenas alterando `DATABASE_URL` e rodando migrações. |
| **ORM** | SQLAlchemy 2.0 — modelos em Python, portáveis entre bancos. |
| **Migrações** | Alembic — versiona o esquema do banco. |
| **Leitura/gravação de tags** | `mutagen` — suporta ID3, Vorbis Comments, MP4, etc. |
| **Fingerprint acústico** | `chromaprint` / `pyacoustid` — detecta mesma música mesmo com nomes diferentes. |
| **Streaming de áudio** | HTTP com suporte a header `Range` (permite avançar/voltar no player sem baixar tudo). |
| **Frontend** | HTML/JS leve (ou framework mínimo). Consome a API REST do backend. |
| **Lixeira** | Diretório `.trash/` dentro do projeto ou caminho configurável, com registro do caminho original para restauração. |
| **Nunca apagar diretamente** | Exclusões sempre vão para a lixeira primeiro. |

---

## 3. Stack Tecnológica

- **Backend:** Python + FastAPI
- **ORM/Banco:** SQLAlchemy 2.0 + Alembic (SQLite inicial; PostgreSQL futuro)
- **Metadados de áudio:** mutagen
- **Fingerprint:** pyacoustid / chromaprint
- **Frontend:** HTML, CSS, JS (vanilla) — player nativo `<audio>`
- **Containerização:** Docker + Docker Compose
- **Variáveis de ambiente:** `.env` para `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, porta, etc.

---

## 4. Modelo de Dados (resumido)

Tabelas principais (abstratas via SQLAlchemy):

- `artists` — id, nome, nome_normalizado, created_at
- `albums` — id, título, artista_id, ano, capa_caminho
- `tracks` — id, título, artista_id, album_id, número_faixa, gênero, ano, caminho_arquivo, formato, tamanho_bytes, duração_segundos, file_hash, partial_hash, fingerprint, duplicate_of_id, duplicate_method, duplicate_confidence, trashed_at, trashed_original_path, created_at, updated_at
- `playlists` (fase futura) — id, nome
- `playlist_tracks` — playlist_id, track_id, posição
- `trashed_items` — id, track_id, caminho_original, caminho_trash, data_exclusão

---

## 5. Detecção de Duplicidade (4 camadas)

Executada durante o scan/importação, antes de gravar no banco:

| Camada | Critério | Custo | Confiabilidade |
|--------|----------|-------|----------------|
| 1 | Nome de arquivo + tamanho | Muito baixo | Baixa |
| 2 | Hash parcial (SHA-256 de início + fim do arquivo) | Baixo | Média/alta |
| 3 | Hash completo (SHA-256 do arquivo inteiro) | Médio (I/O) | Muito alta |
| 4 | Fingerprint acústico (chromaprint) | Alto (CPU) | Alta (mesma música, formatos diferentes) |

Resultado salvo em `tracks.duplicate_of_id`, `duplicate_method` e `duplicate_confidence`.

---

## 6. Fluxos Principais

### A. Importação / Scan
1. Usuário define o diretório raiz da biblioteca.
2. Backend percorre recursivamente pastas (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`).
3. Para cada arquivo: extrai metadados com `mutagen`, calcula hash/parcial, verifica duplicidade, grava no banco.

### B. Edição de Metadados
1. Usuário edita título, artista, álbum, gênero, ano, número da faixa, capa.
2. Backend atualiza o banco e grava as tags de volta no arquivo de áudio (`mutagen`).
3. Se artista/álbum novo, cria registros nas tabelas respectivas.

### C. Sugestão de Metadados
Ao adicionar nova música, o backend consulta artistas/álbuns já cadastrados com nomes similares e sugere para autocompletar.

### D. Organização de Arquivos
1. Regra configurável: `{Artista}/{Álbum}/{Número} - {Título}.{ext}`
2. `dry_run=true` preview: mostra de onde → para onde.
3. Execução real: move arquivos no disco e atualiza `caminho_arquivo` no banco.

### E. Lixeira (Trash)
1. `DELETE` move arquivo para `trash/<timestamp>_<nome>` e registra caminho original.
2. `GET /api/trash` lista itens restauráveis.
3. `POST /api/trash/:id/restore` move de volta.
4. `DELETE /api/trash/:id` exclui permanente.

---

## 7. Plano de Implementação por Fases

### Fase 1 — Fundação e banco abstrato (1-2 semanas)
- [ ] Projeto FastAPI + SQLAlchemy 2.0 + Alembic.
- [ ] `DATABASE_URL` via `.env` (padrão: SQLite).
- [ ] Modelos: `artists`, `albums`, `tracks`.
- [ ] Endpoint para definir diretório raiz da biblioteca.
- [ ] Scan recursivo de pastas e indexação no banco.
- [ ] Endpoint `GET /api/tracks`.
- [ ] Dockerfile com suporte a SQLite/PostgreSQL.

### Fase 2 — Detecção de duplicidade por hash (1 semana)
- [ ] SHA-256 completo e parcial (início + fim do arquivo).
- [ ] Verificação de duplicidade no scan.
- [ ] Colunas: `file_hash`, `partial_hash`, `duplicate_of_id`, `duplicate_method`, `duplicate_confidence`.
- [ ] Endpoint `GET /api/duplicates`.

### Fase 3 — Fingerprint acústico (opcional, 1 semana)
- [ ] Integração `pyacoustid` / `chromaprint`.
- [ ] Gerar fingerprint para tracks novos e existentes.
- [ ] Detecção de mesma música com nomes diferentes.

### Fase 4 — Edição de metadados e sugestões (1-2 semanas)
- [ ] `PATCH /api/tracks/:id/metadata` — edita banco e grava tags no arquivo.
- [ ] Suporte a capa de álbum (embutida ou `cover.jpg`).
- [ ] `GET /api/suggestions?artist=...&album=...` — sugestões de metadados já salvos.

### Fase 5 — Organização automática de arquivos (1 semana)
- [ ] Regra de nomeação configurável.
- [ ] `POST /api/organize?dry_run=true` — preview.
- [ ] Execução real: move arquivos e atualiza banco.

### Fase 6 — Lixeira intermediária (1 semana)
- [ ] Diretório `trash/` com registro de caminho original.
- [ ] `DELETE` move para lixeira (soft delete no disco).
- [ ] `GET /api/trash`, `POST /api/trash/:id/restore`, `DELETE /api/trash/:id`.

### Fase 7 — Frontend e player (1-2 semanas)
- [ ] Interface para navegar artistas, álbuns, faixas.
- [ ] `<audio>` com suporte a `Range` (seek).
- [ ] Busca por título/artista/álbum.
- [ ] Telas de duplicatas e lixeira.
- [ ] Botões para editar metadados e organizar pasta.

---

## 8. Critérios de Aceitação (MVP)

- [ ] Rodar com `docker compose up` usando SQLite por padrão.
- [ ] Adicionar pasta de músicas e ver listagem no navegador.
- [ ] Ouvir uma música pelo player web (play/pause/volume/progresso).
- [ ] Detectar pelo menos um duplicado por hash parcial.
- [ ] Editar metadados de uma faixa e ver a tag gravada no arquivo.
- [ ] Mover um arquivo para a lixeira e restaurá-lo.
- [ ] Trocar `DATABASE_URL` para PostgreSQL e rodar migrações sem alterar código Python.

---

## 9. Riscos e Mitigações

| Risco | Mitigação |
|-------|-----------|
| Arquivos movidos/renomeados fora do app | Caminhos no banco ficam desatualizados; adicionar opção de "rescan" para corrigir caminhos órfãos. |
| Fingerprint lento | Executar em background (task queue) para não travar a API. |
| Troca de banco quebrando queries | Usar apenas ORM/Alchemy; evitar SQL cru. |
| Perda de dados na organização | Sempre `dry_run` antes de executar; manter backup da pasta antes de mover em massa. |

---
