# Toca SonicAura

Aplicação web para gerenciar e ouvir músicas armazenadas em um diretório local, com streaming de áudio nativo, edição de metadados, extração de capas, detecção de duplicatas, organização automática de arquivos e lixeira intermediária segura.

**Nome do projeto:** *Toca SonicAura* — remete ao ato de tocar ("Toca") e à ideia de um abrigo/ambiente de som ("SonicAura").

**Slug sugerido para repositório:** `toca-sonicaura` ou `sonicaura`

---

## Visão Geral

O usuário aponta o app para uma pasta de músicas local. O sistema indexa os arquivos recursivamente em segundo plano, extrai metadados e capas, permite ouvir as músicas diretamente pelo navegador com suporte a *seek* (HTTP `Range`), detecta duplicatas por hash e impressão digital acústica, edita tags gravando nos arquivos e organiza pastas de maneira automatizada e segura com lixeira intermediária.

---

## Status de Desenvolvimento das Funcionalidades

### Estrutura e Autenticação
- [x] Arquitetura de banco abstrato: SQLite por padrão, alternável para PostgreSQL via `DATABASE_URL` (SQLAlchemy 2.0 + Alembic).
- [x] Configuração centralizada de ambiente via `.env` (`pydantic-settings`).
- [x] Autenticação de usuários via JWT (registro, login e `/api/auth/me`) com senhas hasheadas em `bcrypt`.
- [ ] Endpoints completos de catálogo (`tracks`, `artists`, `albums`).

### Indexação e Streaming
- [x] Scan recursivo básico com extração de metadados via `mutagen` (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`) e fallback inteligente.
- [x] Streaming de áudio nativo com suporte a cabeçalho HTTP `Range` (seek).
- [x] Processamento assíncrono em background com endpoint de progresso (`GET /api/scan/status`).
- [x] Scan incremental (`mtime` + tamanho) e detecção de arquivos órfãos (`is_missing`).
- [x] Extração e cache de capas de álbuns (`GET /api/albums/:id/cover`), embutidas ou externas (`cover.jpg`, `folder.jpg`…).

### Duplicatas e Qualidade
- [x] Detecção em 4 camadas: nome+tamanho, hash parcial (início/fim), hash completo e fingerprint acústico (`chromaprint`).
- [x] Heurística de sugestão de original vs duplicata (sem perdas > bitrate > metadados > tamanho > mais antiga).
- [x] Resolução interativa de duplicatas pelo usuário (manter, inverter ou ignorar falso positivo), com aba "Duplicatas" no frontend.

### Metadados e Organização
- [x] Edição de metadados com gravação física nos arquivos de áudio (MP3, FLAC, M4A, OGG e WAV com ID3), pela interface ou por `PATCH /api/tracks/{id}/metadata`.
- [x] Sugestão de autocompletar para artistas e álbuns existentes (`GET /api/suggestions`, sem acentos e tolerante a erros de digitação).
- [x] Organização automática de arquivos com regras configuráveis, sanitização de caminhos e pré-visualização obrigatória (`dry_run` + `plan_hash`); aba "Organizar" no frontend.

### Segurança e Interface
- [x] Lixeira intermediária com `shutil.move` (suporte a diferentes partições/discos), restauração que nunca sobrescreve e exclusão definitiva; aba "Lixeira" no frontend.
- [x] Frontend inicial em Next.js (React + TypeScript): lista de faixas, busca, botão de scan e player nativo `<audio>` (play/pause/seek/volume/anterior/próxima). Interface completa fica para a Fase 6.

---

## Arquitetura

```
Frontend SPA (Next.js / TypeScript)
          ^
          | (REST + HTTP Range Stream / CORS)
          v
FastAPI (Backend Assíncrono)
    ├── SQLAlchemy 2.0 / Alembic ──> Banco (SQLite | PostgreSQL)
    ├── mutagen / chromaprint     ──> Leitura/Gravação de Tags e Áudio
    └── Filesystem Local         ──> Pasta de Músicas + .trash/ + Cache de Capas
```

---

## Requisitos

- Python 3.11+ (desenvolvido com Python 3.13)
- uv ou pip / virtualenv
- Docker e Docker Compose (opcional)
- Bibliotecas do sistema para Chromaprint/AcoustID (quando habilitado o fingerprint acústico)

---

## Instalação e Execução

### Localmente (com uv ou pip)

```bash
cd backend

# Criar ambiente virtual e instalar dependências
uv sync # ou: pip install -e .

# Configurar variáveis de ambiente
cp .env.example .env

# Executar migrações do banco
alembic upgrade head

# Iniciar o servidor
uvicorn app.main:app --reload
```

Acesse a API e documentação interativa em: `http://localhost:8000/docs`.

> **Duplicatas:** o scan roda a detecção ao terminar. Resoluções do usuário são preservadas
> (um falso positivo "ignorado" não volta). Para o fingerprint acústico instale `ffmpeg` e
> `libchromaprint` (`apt install ffmpeg libchromaprint1`); o Dockerfile já faz isso.
> A lixeira já recebe os arquivos descartados (`TRASH_DIR` + auditoria em `trashed_items`);
> listar/restaurar/excluir definitivamente continua na Fase 5.

> **Metadados e capas:** a edição grava as tags numa cópia temporária e só então substitui o
> arquivo (se algo falhar, o original fica intacto); depois o banco é preenchido relendo o arquivo,
> então um novo scan não vê nada de novo. A capa do álbum vem da imagem embutida (que vai para
> `COVERS_DIR`) ou de `cover/folder/front.jpg|png|webp` na pasta; o "Álbum Desconhecido" não recebe capa.
> Após atualizar, rode `alembic upgrade head` (nova coluna `albums.capa_verificada`).

> **Lixeira:** `DELETE /api/tracks/{id}` move o arquivo para `TRASH_DIR/<timestamp>_<nome>` e nunca apaga.
> Restaurar recria as pastas e, se o caminho original estiver ocupado, devolve o arquivo como
> `nome (restaurada).ext` (nunca sobrescreve). A exclusão definitiva apaga o arquivo e marca a
> auditoria (`trashed_items.acao = purged`); a faixa fica como registro invisível, sem hashes.
> **Organizar:** nomes são sanitizados (`/ \ : * ? " < > |` viram `_`, nomes reservados do Windows e
> pontos/espaços finais são tratados). Faixas em conflito (mesmo destino ou destino ocupado) ficam
> onde estão. A execução é tudo-ou-nada: se um movimento falhar, os anteriores são desfeitos.
> Faixas fora do `MUSIC_DIR` não são movidas, e imagens soltas na pasta (`folder.jpg`) não acompanham
> as faixas.

> O estado do scan fica na memória do processo: rode o uvicorn com um único worker (o padrão).
> Se você já tem um banco, rode `alembic upgrade head` para criar as colunas `mtime`, `bitrate` e `is_missing`.

### Frontend (Next.js)

```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
```

Abra `http://localhost:3000`, clique em **Escanear biblioteca** e toque uma faixa.

### Com Docker

```bash
# MUSIC_HOST_DIR = pasta de músicas no seu computador (padrão: ./musicas)
MUSIC_HOST_DIR=/caminho/das/suas/musicas docker compose up --build
```

Frontend em `http://localhost:3000` e API em `http://localhost:8000/docs`. O banco fica em
`./data/backend` e a lixeira em `./data/trash`. A imagem do backend instala o `uv` pelo PyPI
(não depende do `ghcr.io`) e traz `ffmpeg` e `libchromaprint` para o fingerprint acústico.

---

## Variáveis de Ambiente (`.env`)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `DATABASE_URL` | `sqlite:///./data/catalog.db` | String de conexão SQLAlchemy. Troque para PostgreSQL quando desejar. |
| `MUSIC_DIR` | `./musicas` | Diretório raiz da sua biblioteca de músicas. |
| `TRASH_DIR` | `./trash` | Diretório da lixeira intermediária. |
| `COVERS_DIR` | `./data/covers` | Diretório de cache para capas extraídas. |
| `PORT` | `8000` | Porta do servidor backend. |
| `DEBUG` | `false` | Ativa recarregamento automático e logs detalhados. |
| `ORGANIZE_TEMPLATE` | `{Artista}/{Álbum}/{Número} - {Título}.{ext}` | Regra padrão da organização. Campos: `{Artista}` (do álbum), `{ArtistaFaixa}`, `{Álbum}`, `{Número}`, `{Título}`, `{Ano}`, `{Gênero}`, `{ext}`. |
| `ENABLE_FINGERPRINT` | `true` | Liga a camada 4 (fingerprint acústico; CPU intensiva). Exige `libchromaprint` e `ffmpeg` no sistema; se faltarem, a camada é pulada. |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Origens permitidas no CORS, separadas por vírgula. |

---

## Endpoints Principais (Planejados)

| Método | Caminho | Descrição |
|--------|---------|-----------|
| `POST` | `/api/auth/login` | Autenticação de usuário com geração de token JWT |
| `GET` | `/api/auth/me` | Retorna dados do usuário autenticado |
| `POST` | `/api/scan` | Dispara o scan incremental em background (202 + id da tarefa; 409 se já houver um rodando) |
| `GET` | `/api/scan/status` | Progresso do scan: `state`, `total`, `processed`, `added`, `updated`, `unchanged`, `missing`, erros |
| `GET` | `/api/tracks` | Lista faixas indexadas com paginação e filtros (`q` busca em título, artista e álbum) |
| `GET` | `/api/stream/{id}` | Streaming de áudio da faixa com suporte a seek (`Range`) |
| `GET` | `/api/albums/{id}/cover` | Retorna a capa do álbum em cache |
| `GET` | `/api/duplicates` | Lista grupos de duplicatas pendentes (recomendada + duplicatas) |
| `POST` | `/api/duplicates/detect` | Reanalisa duplicatas em background, sem reescanear o disco |
| `POST` | `/api/duplicates/{id}/resolve` | Resolve a duplicata `{id}` com `{"action": "keep" \| "invert" \| "ignore"}`; `keep`/`invert` movem o arquivo descartado para a lixeira |
| `PATCH` | `/api/tracks/{id}/metadata` | Atualiza metadados no banco e grava no arquivo físico (só os campos enviados; `null`/`""` apaga a tag) |
| `GET` | `/api/suggestions?q=&tipo=` | Sugestões de artistas/álbuns já existentes (`tipo`: `artista`, `album` ou `todos`) |
| `POST` | `/api/organize?dry_run=` | Organiza arquivos pelo template. `dry_run=true` (padrão) só simula e devolve um `plan_hash`; `dry_run=false` exige esse `plan_hash` e recusa (409) se algo mudou desde a pré-visualização |
| `DELETE` | `/api/tracks/{id}` | Move faixa para a lixeira intermediária |
| `GET` | `/api/trash` | Lista arquivos presentes na lixeira |
| `POST` | `/api/trash/{id}/restore` | Restaura arquivo para o caminho original |
| `DELETE` | `/api/trash/{id}` | Exclusão definitiva do disco e do banco |

---

## Roadmap

- **Fase 1:** Fundação, scan básico, streaming com `Range` e player web inicial.
- **Fase 2:** Scan incremental e processamento em segundo plano (background tasks).
- **Fase 3:** Detecção e resolução de duplicatas (hash e fingerprint acústico).
- **Fase 4:** Edição de metadados, extração de capas e sugestões.
- **Fase 5:** Lixeira intermediária segura e organização automática de arquivos.
- **Fase 6:** Interface web completa, busca avançada e polimento.

---

## Licença

Este projeto está sob a licença MIT.
