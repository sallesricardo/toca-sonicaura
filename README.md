# Toca SonicAura

Aplicação web para gerenciar e ouvir músicas armazenadas em um diretório local, com edição de metadados, detecção de duplicatas, organização automática de arquivos e lixeira intermediária.

**Nome do projeto:** *Toca SonicAura* — remete ao ato de tocar ("Toca") e à ideia de um abrigo/ambiente de som ("SonicAura").

**Slug sugerido para repositório:** `toca-sonicaura` ou `sonicaura`

## Visão Geral

Apontar o app para uma pasta de músicas. O sistema indexa os arquivos, extrai metadados (artista, álbum, título, gênero, ano, capa), detecta duplicatas por nome/tamanho/hash/fingerprint acústico, permite editar metadados gravando de volta nos arquivos de áudio, organizar a biblioteca automaticamente com base nos metadados e excluir arquivos com segurança via lixeira intermediária.

Tudo é acessível pelo navegador através de uma API REST e um player de áudio nativo.

## Funcionalidades

### Já planejadas / em desenvolvimento
- [x] Banco abstrato: SQLite por padrão, trocável para PostgreSQL via `DATABASE_URL` (SQLAlchemy + Alembic).
- [x] Scan recursivo de pastas (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`).
- [x] Indexação no banco com metadados extraídos via `mutagen`.
- [x] Detecção de duplicidade: nome+tamanho, hash parcial, hash completo, fingerprint acústico.
- [x] Edição de metadados com gravação nos arquivos de áudio.
- [x] Sugestão de metadados já salvos (artista/álbum existentes).
- [x] Organização automática de arquivos com regra configurável (`{Artista}/{Álbum}/{N} - {Título}.{ext}`).
- [x] Lixeira intermediária: exclusões movidas para `.trash/` com registro de caminho original.
- [x] Player web com suporte a *seek* (header HTTP `Range`).
- [ ] Frontend completo (navegação, busca, duplicatas, lixeira).
- [ ] Autenticação simples para acesso remoto.

## Arquitetura

```
Navegador <-> FastAPI (Backend) <-> SQLAlchemy/Alembic <-> Banco (SQLite | PostgreSQL)
                                            |
                                    Diretório de músicas + .trash/
```

- **ORM:** SQLAlchemy 2.0 — modelos portáveis entre bancos.
- **Migrações:** Alembic.
- **Tags de áudio:** mutagen.
- **Fingerprint:** chromaprint / pyacoustid.
- **Streaming:** HTTP com suporte a `Range`.

## Requisitos

- Python 3.11+
- Docker e Docker Compose (opcional, recomendado)
- Mutagen, chromaprint/pyacoustid (instalados via requirements)

## Instalação

### Com Docker (recomendado)

```bash
# Clone ou crie a pasta do projeto
cd gerenciador-musica

# Copie o arquivo de variáveis de ambiente
cp .env.example .env

# Ajuste MUSIC_DIR para o caminho da sua biblioteca de músicas
# O padrão usa SQLite em ./data/catalog.db

docker compose up --build
```

Acesse: `http://localhost:8000` (ou a porta configurada).

### Localmente (sem Docker)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure o .env com DATABASE_URL e MUSIC_DIR

# Rode as migrações
alembic upgrade head

# Inicie o backend
uvicorn backend.main:app --reload
```

## Variáveis de Ambiente (`.env`)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `DATABASE_URL` | `sqlite:///./data/catalog.db` | String de conexão do banco. Troque para PostgreSQL quando quiser. |
| `MUSIC_DIR` | `./musicas` | Caminho absoluto da pasta com as músicas. |
| `TRASH_DIR` | `./trash` | Caminho da lixeira intermediária. |
| `PORT` | `8000` | Porta do backend. |

## Trocar de SQLite para PostgreSQL

1. Altere `DATABASE_URL` no `.env`:

```
DATABASE_URL=postgresql+psycopg2://usuario:senha@localhost:5432/musicadb
```

2. Rode as migrações:

```bash
alembic upgrade head
```

Não é necessário alterar nenhum código Python graças ao SQLAlchemy.

## Endpoints Principais (resumo)

| Método | Caminho | Descrição |
|--------|---------|-----------|
| `GET` | `/api/tracks` | Listar faixas indexadas |
| `GET` | `/api/artists` | Listar artistas |
| `GET` | `/api/albums` | Listar álbuns |
| `GET` | `/api/stream/:id` | Stream de áudio (suporte a `Range`) |
| `GET` | `/api/duplicates` | Listar possíveis duplicatas |
| `PATCH` | `/api/tracks/:id/metadata` | Editar metadados (banco + arquivo) |
| `POST` | `/api/organize` | Organizar arquivos no disco (`dry_run` opcional) |
| `DELETE` | `/api/tracks/:id` | Mover para lixeira |
| `GET` | `/api/trash` | Listar itens na lixeira |
| `POST` | `/api/trash/:id/restore` | Restaurar da lixeira |
| `DELETE` | `/api/trash/:id` | Exclusão permanente |

## Roadmap

- **Fase 1:** Fundação, banco abstrato, scan e listagem.
- **Fase 2:** Detecção de duplicidade por hash.
- **Fase 3:** Fingerprint acústico.
- **Fase 4:** Edição de metadados e sugestões.
- **Fase 5:** Organização automática de arquivos.
- **Fase 6:** Lixeira intermediária.
- **Fase 7:** Frontend e player web.

## Licença

Este projeto está sob a licença MIT.
