# Planejamento — Toca SonicAura

**Objetivo:** Aplicação web **Toca SonicAura** para gerenciar e ouvir músicas armazenadas em um diretório local, com suporte a streaming de áudio com seek, edição de metadados, extração de capas, detecção e resolução de duplicatas, organização automática de arquivos e lixeira intermediária segura.

---

## 1. Visão do Produto

O usuário aponta o aplicativo para uma pasta de músicas (ex: `/home/ricardo/Musicas` ou `./musicas`). O sistema:

1. **Escaneia a pasta e indexa os arquivos** de forma incremental e assíncrona (não bloqueante), extraindo metadados e capas.
2. **Reproduz as faixas imediatamente** pelo navegador através de um player web nativo com suporte a streaming com *seek* (HTTP `Range`).
3. **Extrai e edita metadados** (artista da faixa, artista do álbum, álbum, título, gênero, ano, capa), gravando de volta nos arquivos de áudio.
4. **Detecta e permite resolver duplicatas** por nome/tamanho, hash parcial/completo e fingerprint acústico (Chromaprint), sugerindo qual manter com base na qualidade/bitrate.
5. **Organiza os arquivos no disco** com regras configuráveis e sanitização de caminhos, sempre com suporte a pré-visualização (`dry_run`).
6. **Move exclusões para lixeira intermediária** (com `shutil.move` para suportar diferentes discos/partições) antes de qualquer exclusão definitiva.
7. **Sugere metadados existentes** para reaproveitamento em edições e novas importações.

---

## 2. Decisões Arquiteturais

| Decisão | Justificativa |
|---------|---------------|
| **Banco abstrato desde o início** | SQLAlchemy 2.0 + Alembic. Começa com SQLite (arquivo único, zero config). Troca para PostgreSQL apenas alterando `DATABASE_URL` e rodando migrações. |
| **ORM sem SQL cru** | Modelos padronizados em SQLAlchemy, portabilidade garantida. |
| **Player e Streaming antecipados** | O core loop de ouvir música deve funcionar desde a primeira fase para entregar valor imediato. |
| **Scan em Background & Incremental** | Scans não devem bloquear requisições HTTP. Verificação de `mtime` e `tamanho_bytes` evita reprocessar bibliotecas inteiras. Status e progresso acompanhados via endpoint/polling/SSE. |
| **Leitura/gravação de tags** | `mutagen` — biblioteca padrão do ecossistema Python para ID3, Vorbis Comments, MP4/AAC, FLAC, etc. |
| **Fingerprint acústico** | `chromaprint` / `pyacoustid` — guardado como campo de texto longo (`Text`), identificando faixas iguais mesmo com tags ou formatos diferentes. |
| **Streaming de áudio** | FastAPI com suporte ao header `Range` (FileResponse / streaming chunked), permitindo seek fluido no `<audio>`. |
| **Extração e Cache de Capas** | Capas embutidas são extraídas durante o scan e armazenadas em cache local (`./data/covers/`), evitando ler arquivos pesados de áudio a cada requisição de interface. |
| **Movimentação segura de arquivos** | `shutil.move` em vez de `os.rename`, garantindo funcionamento correto caso a pasta de músicas e a lixeira estejam em discos/pontos de montagem distintos (`EXDEV`). |
| **Sanitização de caminhos** | Sanitização automática de caracteres ilegais (`/`, `\`, `:`, `*`, `?`, `"`, `<`, `>`, `|`) para evitar quebras em diferentes sistemas operacionais ao organizar pastas. |
| **Frontend** | SPA moderna em Next.js (React + TypeScript). Consome a API REST do FastAPI com suporte a streaming de áudio e CORS configurado. |

---

## 3. Stack Tecnológica

- **Backend:** Python 3.11+ / FastAPI
- **ORM & Migrações:** SQLAlchemy 2.0 + Alembic (SQLite inicial; PostgreSQL pronto para uso)
- **Metadados de áudio:** mutagen
- **Fingerprint:** pyacoustid / chromaprint
- **Streaming:** HTTP `Range` nativo no backend
- **Frontend:** Next.js (React / TypeScript), Tailwind CSS, player de áudio nativo HTML5/Web Audio
- **Containerização:** Docker + Docker Compose (serviços `backend` e `frontend`)
- **Configurações:** Variáveis de ambiente (`.env`) para `DATABASE_URL`, `MUSIC_DIR`, `TRASH_DIR`, `COVERS_DIR`, `PORT`, etc.

---

## 4. Modelo de Dados

Tabelas principais no SQLAlchemy:

- **`users`** (Autenticação JWT):
  - `id`: Integer (PK)
  - `username`: String(100), unique, index
  - `hashed_password`: String(255)
  - `is_active`: Boolean, default=True
  - `created_at`: DateTime

- **`artists`**:
  - `id`: Integer (PK)
  - `nome`: String(255), index
  - `nome_normalizado`: String(255), index (para busca case-insensitive e sem acentos)
  - `created_at`: DateTime

- **`albums`**:
  - `id`: Integer (PK)
  - `titulo`: String(255), index
  - `artista_id`: ForeignKey(`artists.id`), index, nullable (artista principal do álbum)
  - `ano`: Integer, nullable
  - `capa_caminho`: String(500), nullable (caminho da imagem em cache ou cover.jpg externo)
  - `created_at`: DateTime

- **`tracks`**:
  - `id`: Integer (PK)
  - `titulo`: String(255), index
  - `artista_id`: ForeignKey(`artists.id`), index, nullable (artista da faixa)
  - `album_id`: ForeignKey(`albums.id`), index, nullable
  - `numero_faixa`: Integer, nullable
  - `genero`: String(100), nullable
  - `ano`: Integer, nullable
  - `caminho_arquivo`: String(1000), nullable=False (relativo ao `MUSIC_DIR`)
  - `formato`: String(20), nullable (ex: mp3, flac)
  - `bitrate`: Integer, nullable (kbps)
  - `tamanho_bytes`: BigInteger, nullable
  - `mtime`: Float, nullable (para scan incremental)
  - `duracao_segundos`: Float, nullable
  - `file_hash`: String(64), index, nullable (SHA-256 do arquivo)
  - `partial_hash`: String(64), index, nullable (SHA-256 de início + fim)
  - `fingerprint`: Text, index, nullable (Chromaprint base64 - campo longo)
  - `duplicate_of_id`: ForeignKey(`tracks.id`), index, nullable (auto-relacionamento)
  - `duplicate_method`: String(20), nullable (`hash`, `partial_hash`, `fingerprint`, `filename_size`)
  - `duplicate_confidence`: Float, default=0.0
  - `is_duplicate_resolved`: Boolean, default=False (se usuário já validou ou ignorou)
  - `is_deleted`: Boolean, default=False, index=True (soft-delete simples)
  - `created_at`: DateTime
  - `updated_at`: DateTime

- **`trashed_items`** (Auditoria da Lixeira):
  - `id`: Integer (PK)
  - `track_id`: ForeignKey(`tracks.id`), index
  - `caminho_original`: String(1000)
  - `caminho_trash`: String(1000)
  - `acao`: String(50), default="trashed" (ex: trashed, restored, purged)
  - `data_exclusao`: DateTime
  - `data_restauracao`: DateTime, nullable

---

## 5. Detecção e Resolução de Duplicidades

### Camadas de Detecção

| Camada | Critério | Custo | Confiabilidade | Quando Executar |
|--------|----------|-------|----------------|-----------------|
| 1 | Nome do arquivo + tamanho exato | Quase zero | Baixa (nomes iguais podem ser versões distintas) | Scan inicial rápido |
| 2 | Hash parcial (SHA-256 de 64KB do início + 64KB do fim) | Muito baixo | Alta para arquivos idênticos | Scan geral |
| 3 | Hash completo (SHA-256 integral) | Médio (I/O) | Total para arquivos byte-a-byte idênticos | Confirmação da Camada 2 |
| 4 | Fingerprint acústico (Chromaprint) | Alto (CPU) | Alta para mesma música em formatos/bitrates distintos | Processamento em background |

### Heurística para Sugestão de Original vs Duplicata

Ao detectar duas faixas equivalentes:
1. Preferência por formato sem perdas (`flac`, `wav` > `mp3`, `aac`).
2. Maior bitrate (`320 kbps` > `128 kbps`).
3. Maior quantidade de metadados preenchidos (com capa, ano, número da faixa).
4. A faixa menos recomendada é associada como `duplicate_of_id` da de maior qualidade.

### Resolução pelo Usuário
- O usuário pode acessar a tela de duplicatas e decidir:
  - **Manter Recomendada & Mover Outra para Lixeira**: move a duplicata para a lixeira.
  - **Inverter**: definir a outra como principal.
  - **Ignorar (Falso Positivo)**: marca como resolvido mantendo ambas no catálogo.

---

## 6. Fluxos de Funcionamento

### A. Scan Incremental e Não-Bloqueante
1. O usuário aciona a varredura (`POST /api/scan`). O backend responde imediatamente com um ID de tarefa.
2. Em background, o sistema percorre o `MUSIC_DIR` (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`).
3. Para cada arquivo, verifica se o caminho já existe e se o `mtime` / `tamanho_bytes` mudaram:
   - Se inalterado: pula reindexação pesada.
   - Se novo ou alterado: extrai metadados via `mutagen`.
   - **Regra de Fallback para tags ausentes:** Se o arquivo não possuir tags de título, utiliza o nome limpo do arquivo; se não houver artista ou álbum, associa automaticamente a "Artista Desconhecido" e "Álbum Desconhecido".
   - Extrai capa para `./data/covers/`, calcula hashes e atualiza o banco.
4. O frontend consulta `GET /api/scan/status` para exibir barra de progresso.

### B. Streaming e Player
1. `GET /api/stream/{track_id}` atende requisições HTTP com cabeçalho `Range: bytes=start-end`.
2. O player nativo HTML5 avança e retrocede instantaneamente em qualquer ponto da faixa sem baixar todo o arquivo.

### C. Edição de Metadados e Sugestões
1. O usuário altera tags no frontend e envia `PATCH /api/tracks/{id}/metadata`.
2. O backend atualiza o banco de dados e grava as tags físicas no arquivo usando `mutagen`.
3. Ao cadastrar novos arquivos ou editar, `GET /api/suggestions` sugere artistas e álbuns já presentes na base com correspondência aproximada.

### D. Organização de Arquivos com Sanitização
1. Regra configurável: `{Artista}/{Álbum}/{Número} - {Título}.{ext}`.
2. O sistema sanitiza caracteres incompatíveis (`/`, `:`, `?`, etc.) no nome de pastas e arquivos.
3. `POST /api/organize?dry_run=true`: retorna simulação de `de -> para` e alerta eventuais colisões de nome.
4. Confirmação do usuário (`POST /api/organize?dry_run=false`): move os arquivos no disco (`shutil.move`) e atualiza os caminhos no banco em uma transação segura.

### E. Lixeira Segura
1. Exclusão: `DELETE /api/tracks/{id}` move o arquivo para `{TRASH_DIR}/{timestamp}_{nome_original}` usando `shutil.move` e marca o registro.
2. Restauração: `POST /api/trash/{id}/restore` move o arquivo de volta ao seu caminho original (recriando diretórios pai caso tenham sido removidos).
3. Exclusão definitiva: `DELETE /api/trash/{id}` apaga fisicamente o arquivo do disco e remove o registro do banco.

---

## 7. Cronograma Revisado por Fases

### Fase 1 — Fundação, Scan Básico e Player Inicial
*Objetivo: Ter uma aplicação funcional que já toca música.*
- [x] Configuração do projeto FastAPI + SQLAlchemy 2.0 + Alembic com suporte SQLite/Postgres.
- [x] Autenticação básica com usuário/senha + JWT (`POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`).
- [x] Endpoint de scan básico de diretório com `mutagen` (com fallback de tags para nome de arquivo e "Artista Desconhecido") e gravação de artistas, álbuns e faixas.
- [x] Endpoint de streaming com suporte a cabeçalho `Range` (`GET /api/stream/{id}`).
- [x] Configuração de CORS no FastAPI para comunicação com o frontend.
- [x] Estrutura base da SPA Next.js e player web inicial (listagem de faixas, busca simples, play/pause/seek).
- [x] Dockerfile e Docker Compose funcionais (serviços backend e frontend).

### Fase 2 — Scan Incremental & Background Tasks
*Objetivo: Escalar para grandes bibliotecas sem timeouts.*
- [x] Execução assíncrona do scan (`BackgroundTasks` / Threading).
- [x] Endpoint de status do scan (`GET /api/scan/status`) para acompanhar progresso.
- [x] Otimização incremental por `mtime` e `tamanho_bytes` para não reprocessar arquivos idênticos.
- [x] Detecção de arquivos órfãos (arquivos removidos ou renomeados fora do app).

### Fase 3 — Detecção e Resolução de Duplicatas
*Objetivo: Limpar a biblioteca com precisão.*
- [x] Cálculo de hash parcial (SHA-256 início + fim) e hash completo.
- [x] Integração com `chromaprint` / `pyacoustid` com armazenamento em campo `Text`.
- [x] Algoritmo de recomendação de faixa original (prioridade por formato/bitrate).
- [x] Endpoints e tela para listar e resolver duplicatas (manter recomendada, inverter ou ignorar).

### Fase 4 — Edição de Metadados e Capas
*Objetivo: Gerenciar tags e identidade visual da coleção.*
- [x] Endpoint `PATCH /api/tracks/{id}/metadata` com gravação física via `mutagen`.
- [x] Extração de capas embutidas para diretório de cache (`./data/covers/`) e endpoint `GET /api/albums/{id}/cover`.
- [x] Suporte a capa externa (`cover.jpg` / `folder.jpg`).
- [x] Endpoint de sugestões (`GET /api/suggestions`) para autocompletar nomes de artistas e álbuns.

### Fase 5 — Lixeira Intermediária e Organização de Arquivos
*Objetivo: Gerenciamento de arquivos no disco sem risco de perda.*
- [x] Lixeira intermediária usando `shutil.move` para suportar volumes/partições diferentes.
- [x] Endpoints de lixeira: listagem, restauração e exclusão permanente.
- [x] Organização automática com regras configuráveis, sanitização de caminhos e prevenção de sobrescrita.
- [x] Suporte obrigatório a `dry_run=true` com preview de alterações antes da execução.

### Fase 6 — Interface Completa, Auditoria e Polimento
*Objetivo: Experiência de usuário fluida e completa.*
- [x] Interface moderna e responsiva (navegação por Artistas, Álbuns, Faixas, Lixeira e Duplicatas).
- [x] Player com fila de reprodução, controle de volume persistente e atalhos de teclado.
- [x] Registro de auditoria de logins e ações administrativas dos usuários.
- [x] Tratamento de erros elegante e feedback visual de ações em massa.

---

## 8. Critérios de Aceitação (MVP)

- [x] Executar com `docker compose up` utilizando SQLite por padrão.
- [x] Apontar uma pasta de músicas, realizar o scan e visualizar as faixas indexadas.
- [x] Ouvir qualquer música no navegador com suporte a seek em qualquer ponto da faixa.
- [x] Identificar duplicatas por hash parcial/completo e exibir sugestão de melhor qualidade.
- [x] Editar os metadados de uma faixa e verificar que o arquivo físico no disco foi atualizado.
- [x] Enviar um arquivo para a lixeira e restaurá-lo com sucesso para o caminho original.
- [x] Alternar `DATABASE_URL` para PostgreSQL e rodar as migrações Alembic com zero alterações de código. (Verificado com PostgreSQL 16: migrações do zero, `alembic check` limpo e os 88 testes passando.)

---

## 9. Riscos e Mitigações

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| **Scan e fingerprint lentos** | Alto | Executar em segundo plano com acompanhamento de progresso; usar scan incremental via `mtime`. |
| **Fingerprint truncado no banco** | Alto | Definir coluna `fingerprint` como `Text` no SQLAlchemy e migração Alembic. |
| **Falha ao mover arquivos entre partições** | Médio | Utilizar `shutil.move` em vez de `os.rename`. |
| **Caracteres inválidos no nome de arquivos** | Médio | Sanitizar rigorosamente os metadados antes de gerar nomes de arquivos e pastas. |
| **Sobrescrita na organização de arquivos** | Crítico | Verificação prévia de colisão de nomes e exigência de confirmação após `dry_run`. |
| **Perda de conexão durante scan longo** | Baixo | Estado do scan armazenado na aplicação, permitindo re-conexão do frontend a qualquer momento. |

---

## 9. Próximos Passos e Melhorias Sugeridas

*Resultado da avaliação pós-Fase 6. Itens marcados já foram aplicados.*

### Segurança
- [x] Remover `POST /api/tracks` e o `PATCH /api/tracks/{id}` legados (aceitavam `caminho_arquivo` arbitrário e ficavam abertos mesmo com login obrigatório).
- [x] Streaming só entrega arquivos de áudio (defesa em profundidade contra leitura de arquivos arbitrários).
- [x] Recusar a subida com login obrigatório e `SECRET_KEY` padrão. Agora, sem `SECRET_KEY`, o app gera uma chave aleatória e a guarda em `data/secret_key` (o valor público do código nunca assina tokens).
- [x] **Login obrigatório para tudo** (`AUTH_REQUIRED`, padrão): tela de login antes do app (`AuthGate`), dependência global que dá 401 em toda rota exceto `/api/health`, login e cadastro; cadastro automático só para a primeira conta (admin). Áudio e capas usam um *token de mídia* (escopo restrito, 24 h, renovado a cada hora) em `?token=`, porque `<audio>`/`<img>` não enviam cabeçalho; o token de acesso nunca vai na URL. Trocar/redefinir a senha revoga as sessões anteriores (`users.token_version`). (O token de mídia na URL foi substituído pelo cookie de sessão; ver abaixo.)
- [x] Limite de tentativas de login por IP+usuário (`LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_SECONDS`), com `429` e registro `login_blocked` na auditoria.
- [x] Restringir o `music_dir` aceito em `POST /api/scan` a `MUSIC_DIR` e subpastas (resolve `..` e links simbólicos; `ALLOW_SCAN_OUTSIDE_MUSIC_DIR=true` libera).
- [x] Ler o IP real atrás de proxy reverso: `TRUSTED_PROXIES` (o `X-Forwarded-For` só é aceito de proxies listados, sem permitir forjar o IP).

### Qualidade e automação
- [x] Testes automatizados de ponta a ponta do frontend (`e2e/`, Playwright com navegador real: navegação, filtros, player/atalhos, fila persistente, ações em massa, edição em lote, login e atividade).
- [x] CI (GitHub Actions, `.github/workflows/ci.yml`): testes do backend em SQLite e PostgreSQL, `alembic check`, lint/tsc/build do frontend, testes E2E e build das imagens Docker.
- [ ] Passar um leitor de tela e checar contraste (acessibilidade).

### Desempenho e escala
- [x] Coluna normalizada para busca (`busca` em faixas, álbuns e artistas; migração 7e096cde5e8f com preenchimento dos dados existentes). A busca sem acentos agora é um `LIKE` no banco, mantido em `apply_meta`. Com 20 mil faixas: faixas ~118→22 ms, álbuns ~129→29 ms. Observação: `LIKE '%x%'` não usa índice btree; o ganho vem de não carregar tudo em Python. Possível passo futuro: índice `pg_trgm` no PostgreSQL. Sugestões (`/api/suggestions`) continuam em Python por causa da tolerância a erros de digitação.
- [x] Estado do scan gravado no banco (`scan_runs`, a cada ~2 s e ao fim; guarda os 20 últimos). Se o servidor reinicia no meio de um scan, ele reaparece como "falhou: interrompido". O progresso ao vivo ainda é em memória, então continua valendo um único worker; para vários workers seria preciso ler o progresso do banco.
- [x] "Tocando agora" entre dispositivos (`PUT/GET /api/now-playing`): estado efêmero em memória (decisão: sem Redis, projeto de um usuário/um worker; só valeria com vários workers ou controle remoto). A tela consulta a cada 5 s e oferece "Continuar aqui". Cada música que começa a tocar vai para a atividade (`track_played`).
- [x] Administração de usuários (`/api/users`, só quem tem a permissão `users.manage`, hoje só o papel `admin`): criar, mudar papel, ativar/desativar, redefinir senha e excluir. A primeira conta vira admin; a migração promove a conta ativa mais antiga; sempre sobra ao menos um admin ativo; ninguém exclui ou desativa a própria conta. Novas permissões entram em `services/permissions.py`. (Lixeira/organizar/duplicatas agora exigem `library.manage`, e trocar a senha invalida os tokens anteriores.)
- [x] Favoritas por usuário (`favorites`): coração na lista, no player e nas playlists, atalho F, filtro "♥ Favoritas" (`?favoritas=true`). Ainda sem tela só de favoritas ordenada por quando foi favoritada nem favoritas em artistas/álbuns.
- [x] Retenção da auditoria: volume medido ≈ 250 registros/dia com um usuário (≈ 90 mil/ano, dezenas de MB). Padrões: `track_played` 90 dias, demais ações 365 dias (`AUDIT_PLAY_RETENTION_DAYS`/`AUDIT_RETENTION_DAYS`, 0 = para sempre), limpeza ao iniciar e diária, e registro `audit_purged`.
- [x] Limpeza manual (com verificação prévia) e exportação CSV/JSON do log, só para administradores (permissão `audit.manage`), no painel "Retenção e exportação" da aba Atividade.

### Funcionalidades
- [x] Fila de reprodução persistente (sobrevive a recarregar a página: fila, faixa atual, posição, aleatório e repetir; abre pausada; faixas que saíram da biblioteca são descartadas).
- [x] Edição de metadados em massa (artista, artista do álbum, álbum, gênero e ano de várias faixas; seleção de todas as faixas do filtro, revisão antes de aplicar, progresso, falhas listadas por faixa).
- [x] **Proxy + sessão por cookie** (sem BFF completo): `rewrites` do Next repassam `/api/*` ao backend (mesma origem, sem CORS); o login grava cookie `httpOnly; SameSite=Lax` (`SESSION_COOKIE_SECURE` atrás de HTTPS), `get_current_user` aceita cookie ou Bearer, escrita só com cookie exige `X-Requested-With`. O front não usa mais `localStorage` nem token de mídia na URL. Destino do proxy é gravado no build (`BACKEND_URL`). O IP do cliente passa a depender de `TRUSTED_PROXIES` + `X-Forwarded-For` de um proxy reverso na frente.
- [x] **Configurações e papéis**: a aba "Admin" virou a engrenagem "Configurações" e passou a incluir Duplicatas. Permissão nova `library.manage` (admin) protege lixeira, organizar e duplicatas; usuário comum vê só a própria atividade (`GET /api/audit` filtrado) e a própria conta (`POST /api/users/me/password`, exige a senha atual, com limite de tentativas). Sem login obrigatório nem proteção, tudo segue liberado como antes.
- [x] Diálogo "Informações" do arquivo (`GET /api/tracks/{id}/info`) e tabela `track_plays` (uma linha por reprodução iniciada, com migração que preenche a partir do log de atividade). **Decisão:** sem consolidação por enquanto (~250 reproduções/dia ≈ 90 mil linhas/ano); se a tabela crescer, consolidar linhas com mais de 30 dias em linhas mensais por usuário+faixa (job diário, atômico e idempotente; definir o fuso do corte do mês) e somar mensal + recente nas leituras.
- [x] **Licenças**: tabela `licenses` (código, nome, link, texto de exibição; CC 4.0, CC0 e domínio público já cadastradas), e em `tracks` os campos `editavel`, `licenca_id` e `url_origem`. Faixa não editável bloqueia a gravação de tags (403/lote). Gestão em Configurações > Licenças e "Licença e origem" no menu da faixa; exibido no diálogo Informações. **Próximos passos para a demo pública:** página de Créditos (TASL: título, autor, fonte, licença), modo demonstração somente leitura, leitura da licença a partir das tags no scan.
- [x] Trocar/remover capa de álbum pela interface (diálogo "Editar metadados"): `PUT`/`DELETE /api/albums/{id}/cover`, só no cache do app (não altera os arquivos de música), e um novo scan não a sobrescreve.
- [x] Playlists (`/api/playlists`): criar, renomear (nome único, sem diferenciar maiúsculas/acentos), apagar, adicionar faixas (a partir da biblioteca, de uma seleção ou salvando a fila), remover e reordenar (botões ▲▼). Faixas na lixeira somem da playlist e voltam se forem restauradas. Criar/renomear/apagar/adicionar entram na auditoria. Fora do escopo por enquanto: arrastar para reordenar, playlists inteligentes, importar/exportar M3U.

- [x] **Cabeçalho reorganizado**: engrenagem no fim do cabeçalho; o botão de escanear virou a seção "Escanear" das Configurações (a barra de progresso continua no cabeçalho); o filtro "♥ Favoritas" virou a aba "Favoritas", depois de Playlists.
- [x] **Escanear e licença só para admin**: `POST /api/scan` e `PATCH /api/tracks/{id}/license` exigem `library.manage` (quando há proteção); a seção "Escanear" é só de admin. Usuário comum só vê licença e se a faixa é editável (diálogo Informações).
- [x] **Revisão de estrutura**: backend com `schemas/` (um módulo por domínio, reexportados em `app.schemas`), regras de playlists, usuários e licença de faixa em `services/` (as rotas só cuidam de HTTP, permissão e auditoria; erros de regra são `DomainError` em `services/errors.py`, traduzidos em `main.py`), roteadores agrupados no `main.py`, código morto removido (`crud.py`) e ruff no CI (`uv run ruff check .`). Frontend com `lib/api/` por domínio (`@/lib/api` continua valendo), `LibraryBrowser` dividido em `components/library/` (`TrackList`, `ArtistGrid`, `AlbumGrid`, `BulkBar`) e `lib/usePaged.ts`, `Header` próprio e `lib/useMediaSession.ts`. Sem mudança de comportamento (225 testes de backend e 24 E2E).
- [x] **Licença lida do arquivo no scan**: `tracks.licenca_arquivo` guarda o que as tags declaram (copyright, link da licença); `licenca_id` só é preenchido se a faixa não tem licença e o link bate com uma cadastrada (comparação ignora http/https, www, idioma e barra final); nunca sobrescreve a escolha do admin. Se o arquivo cita outra licença, o diálogo "Informações" avisa (`diferente`). `url_origem` entra se estiver vazia (WOAF/WOAS). Só arquivos novos ou alterados são relidos.
- [x] **Reler licenças dos arquivos**: `POST /api/scan/licenses` (admin) e botão em Configurações › Escanear; job em background (`kind: "licenses"`) que aplica as mesmas regras do scan às faixas já indexadas, sem reescanear o resto.
- [x] **Correção**: o diálogo Informações checava o disco usando o caminho relativo guardado pelo scan (relativo a MUSIC_DIR), resolvido contra a pasta de execução; agora usa `resolve_track_path` e mostra também o "Caminho completo".
- [x] **Lista sem piscar durante o scan**: recarga em segundo plano não esmaece mais a lista (`usePaged`), e durante o scan ela só recarrega quando entrou/mudou/sumiu alguma faixa, no máximo a cada 3 s (antes: a cada 1 s, sempre).
- [x] **Tag de licença na lista**: o código da licença aparece como etiqueta ao lado do título da faixa (tooltip "Licença: …").
- [x] **MusicBrainz (sugestões)**: desligado por padrão (`MUSICBRAINZ_ENABLED` + `MUSICBRAINZ_CONTACT`). Item "Buscar no MusicBrainz" no menu da faixa (admin): lista candidatos, mostra o que mudaria campo a campo e grava só o que o admin marcar (reaproveita a edição de tags, que respeita "editável"); a capa do lançamento vem do Cover Art Archive. Limite de 1 requisição/s, cache de 24 h em memória, rede simulada nos testes (backend e E2E com servidor falso). Próximos candidatos: AcoustID (identificar por impressão sonora), LRCLIB (letras).
- [x] **AcoustID (identificar pelo som)**: botão "Identificar pelo som" no diálogo do MusicBrainz, ligado por `ACOUSTID_API_KEY` (+ `MUSICBRAINZ_ENABLED` e fpcalc). Usa a impressão sonora já calculada para duplicatas (ou calcula e guarda na hora) e devolve candidatos no mesmo formato, com a nota do AcoustID; o admin escolhe quais campos gravar. Testado só com a rede simulada.
- [x] **Letras (LRCLIB)**: item "Letra" no menu da faixa (todos os usuários, com `LRCLIB_ENABLED`): busca exata por título/artista/álbum/duração e, se falhar, busca aproximada conferindo a duração (±3 s); guarda em `track_lyrics` (texto simples e sincronizado .lrc); admin remove. Exibe o texto sem marcas de tempo; destacar a linha tocando fica para depois. Testado só com a rede simulada.
- [x] **Letra sincronizada**: quando a faixa da letra é a que está tocando e há versão .lrc, o diálogo mostra as linhas com a atual destacada (acompanha o player 4x por segundo, rola até ela respeitando "reduzir movimento") e clicar numa linha leva o player até ali (`PlayerHandle.seekTo`). Sem .lrc ou com outra faixa tocando, mostra o texto simples.
- [x] **Página de Créditos**: `GET /api/credits` lista as faixas licenciadas (título, autor, fonte, licença) e a aba **Créditos** exibe a atribuição TASL com links, mais o botão "Baixar créditos (.txt)".
- [x] **Ordenação por uso**: `GET /api/tracks?sort=tocadas|recentes` (contagem de reproduções / última reprodução, tabela `track_plays`; faixas nunca tocadas ficam no fim). Com login ativo, usuário comum ordena pelas próprias reproduções; admin, pelas de todos (mesma regra do diálogo Informações). No seletor "Ordenar por": "mais tocadas" e "tocadas recentemente", que já começam decrescentes.
- [x] **Licença em massa**: `POST /api/tracks/bulk-license` (admin, até 200 faixas, auditado) e botão "Licença…" na barra do modo Selecionar (só admin), com diálogo "Não alterar / Remover / escolher licença" e "Permitir / Bloquear edição"; seleções maiores são enviadas em lotes de 100.
- [x] **Estado na URL**: a aba (`?aba=playlists|favoritas|creditos|configuracoes`), a seção de Configurações (`secao=`) e a busca, vista, filtros e ordem da biblioteca (`q`, `vista`, `artista`, `album`, `genero`, `ano`, `formato`, `ordem`, `sentido`) ficam na URL via History API (`frontend/lib/urlState.ts`). Recarregar, "voltar" e links mantêm a tela; trocar de aba ou de seção cria entrada no histórico, filtros só substituem a atual. O app segue uma página só (sem rotas do Next); migrar para rotas de verdade fica para se for preciso link direto a playlists ou divisão de código (o `Player` iria para o layout).
- [x] **Fila por usuário no servidor + aba Fila**: tabela `user_queues` (uma linha por usuário: ids em JSON, índice, posição, aleatório, repetir; removida com o usuário), `GET`/`PUT /api/queue` (login obrigatório, até 1000 ids, a última gravação vence, fora da auditoria). O frontend (`lib/useQueueSync.ts`) restaura a fila ao abrir sem tocar, grava com debounce de 1,5 s, a cada 15 s tocando e no `pagehide`, importa uma vez a fila antiga do `localStorage` e não grava se o servidor não respondeu ao abrir. Sem login, segue só no navegador. A aba **Fila** (`components/QueueView.tsx`, `?aba=fila`) reordena por arrastar ou ↑ ↓, remove, limpa e salva como playlist; barra fixa ao rolar e rolagem automática até a faixa tocando. Fila por usuário (não por dispositivo); dois dispositivos tocando ao mesmo tempo disputam a mesma fila (a última gravação vence). Banco continua relacional: a fila é pequena e já é um JSON numa linha.
- [x] **Estatísticas (admin)**: `GET /api/admin/stats` (`services/stats.py`, só leitura, ORM; o caminho `/api/stats` já era o resumo da biblioteca) e a seção Configurações › Estatísticas (`components/Stats.tsx`). Soma o tamanho da lixeira e das capas percorrendo as pastas a cada pedido (botão "Atualizar"); o tamanho do banco vem do arquivo (SQLite) ou de `pg_database_size` (PostgreSQL). Em bibliotecas muito grandes dá para trocar por cache se ficar lento.
- [x] **Aleatório como fila real**: `POST /api/tracks/random` (sorteio com os filtros da lista via `_apply_filters`, exclui ids) e `user_queues.source` (migration b3e8f1a52d70). No frontend, `usePlayerQueue` embaralha a fila ao ligar o aleatório (Fisher–Yates, atual no topo), `próxima`/`anterior` seguem a ordem real, a volta ao começo com repetir sorteia de novo, e um efeito reabastece (+20 quando restam <30 a seguir; histórico de 30, como a fila normal). Playlists/álbuns/duplicatas não têm origem: embaralham só a própria lista. Sorteio por `ORDER BY random()`: ok para dezenas de milhares de faixas; se a biblioteca crescer muito, trocar por amostragem por faixa de ids.
- [x] **Fila normal independente da lista**: `play()` recebe a origem com `sort`/`order` (a ordem da lista) e a fila nasce com a faixa clicada + 30 seguintes (`ORDERED_AHEAD`); um efeito em `usePlayerQueue` busca +20 (`ORDERED_CHUNK`) com `GET /api/tracks?skip=offset` quando restam <30 e mantém 30 já tocadas (`ORDERED_BEHIND`); `offset` (a posição da próxima faixa a entrar) é guardado em `user_queues.source` junto de `sort`/`order`. Clicar na próxima da mesma lista só avança; em outra, recomeça. Fim da lista: com repetir tudo recomeça do início (sem duplicar o que ainda está na fila). `clear` e desligar o aleatório param o reabastecimento. No aleatório, mesmas medidas: nasce com 31, +20 quando restam <30, histórico de 30. Offsets por posição podem deslizar se a lista mudar (faixas novas/removidas) ou, em "mais tocadas/recentes", se as reproduções mudarem durante a audição; duplicadas são descartadas.
- [x] **Aleatório pausado cria fila nova**: `toggleShuffle({playing, listSource})` em `usePlayerQueue`. Ligando com reprodução ativa, embaralha a fila (atual no topo). Pausado/parado, descarta a fila e busca 31 faixas em `POST /api/tracks/random` (origem = última lista exibida, via `onSource` do `LibraryBrowser`, ou a biblioteca toda); a primeira vira a atual, carregada sem tocar. Falha na busca: cai no embaralhamento da fila antiga. Token (`freshQueue`) descarta respostas atrasadas se o usuário desligar antes.
- [x] **Playlist: totais e exportação para pasta**: `PlaylistSummary.tamanho_total` (soma de `tamanho_bytes`) ao lado da duração. `services/playlist_export.py` + rotas em `/api/playlists` (`export-info`, `{id}/export`, `exports/{job}`, `exports/{job}/cancel`; permissão `library.manage`; auditoria `playlist_exported`). A cópia roda em thread (um job por vez, últimos 10 em memória), grava em `.part` + `os.replace`, pula arquivo de mesmo nome e tamanho, confere o espaço livre antes e para o job se o disco encher. Destino = subpasta de `EXPORT_DIR` (decisão: sem caminhos livres do servidor; `..`, absolutos e vazios são recusados; symlinks que o admin pôs dentro da raiz valem, para apontar ao pendrive). Nomes por `sanitize_segment` (regras do FAT) com número na ordem da playlist e `.m3u8` opcional. Limites: o servidor é quem copia (num Docker o pendrive precisa estar montado como volume); não há download em ZIP pelo navegador; o estado dos jobs é em memória (reiniciar perde o progresso, a cópia parcial fica no disco e uma nova exportação completa).
- [x] **Reprodução só conta perto do fim**: `now_playing.beat` registra a execução (`TrackPlay` + atividade `track_played`) quando `position >= play_threshold(duração)` = `max(20, duração − 20)` (duração < 20 s: ao começar; < 40 s: aos 20 s), uma vez por `play_id`, só com a faixa tocando; usa a duração do player ou, sem ela, a da faixa (sem nenhuma, 20 s). Faixa pulada antes disso não conta; avançar o cursor até o fim conta (decisão: não somar tempo realmente ouvido). O rótulo da atividade virou "Ouviu".
- [x] **Podcasts** (migration c6f2a9d41e83): tabelas `podcasts`, `podcast_episodes` (guid único por feed; `status`: disponivel/baixando/baixado/erro/removido), `episode_listens` ("ouvido" por usuário, PK usuário+episódio) e `tracks.kind` (`music`|`podcast`). Episódio baixado vira `Track` (kind podcast, `editavel=False`, caminho absoluto em `PODCASTS_DIR`), então player, fila, playlists, favoritos e `stream` funcionam sem mudança; as listas e contagens da música (`/api/tracks` sem `ids`, `/random`, catálogo, sugestões, stats, organização, duplicatas, lixeira) filtram `kind == 'music'`. `services/safe_http.py` valida cada URL/redirecionamento (http(s), só IPs públicos, sem usuário/senha) e limita o tamanho; `services/podcast_feed.py` (feedparser) lê o feed com ETag/`If-Modified-Since`; `services/podcasts.py` cadastra (guarda até 300 episódios e baixa só o mais recente), checa (novos baixam sozinhos se publicados dentro da retenção), baixa em pool de 2 threads (`.part` + `os.replace`, retoma `baixando` no boot), aplica a retenção (apaga o arquivo, esconde a faixa e marca `removido`; baixar de novo reaproveita a mesma faixa) e agenda (`start_scheduler`: thread de 1 min que reserva cada feed vencido com um `UPDATE` atômico). Permissão `podcasts.manage` (admin); baixar e ouvir valem para qualquer logado; o "ouvido" exige login. Frontend: aba Podcasts (`components/Podcasts.tsx`, `?aba=podcasts`), contadores com polling enquanto há download. Limites conhecidos: DNS que muda entre a checagem e a conexão (rebinding) ainda passaria; a retenção conta do download, não da publicação; sem posição por episódio nem velocidade de reprodução; sem login não há "ouvido".
- [x] **Exportação com conversão para MP3** (opcional, só no destino): `converter` + `qualidade` (128/192/**256**/320/v0) em `POST /api/playlists/{id}/export`. Só o que não é MP3 passa por `ffmpeg` (libmp3lame, ID3v2.3, capa preservada com nova tentativa sem capa, tags vindas do catálogo lidas no planejamento porque a thread não tem sessão); MP3 é copiado byte a byte. Arquivo convertido já no destino é pulado se for mais novo que a origem; o espaço necessário usa a estimativa duração × kbps (ou 40% do original sem duração). Cancelar mata o ffmpeg e apaga o `.part`. `503` sem ffmpeg. Limite: a estimativa é aproximada.

## 10. Pendências e limites conhecidos (atualizado em 22/12/2026)

**Pendente**
- [ ] Passar um leitor de tela e checar contraste (acessibilidade): precisa de teste manual.
- [ ] **Modo demonstração somente leitura** (`DEMO_MODE`): adiado a pedido; bloquearia toda rota que altera dados, para publicar uma instância de demonstração.
- [ ] Documentação do sistema com Astro + Starlight (conteúdo em `docs/`; a instalação do Astro é feita manualmente).

**Limites assumidos (não é bug)**
- Exportação de playlist: quem copia é o servidor; no Docker o pendrive precisa estar montado como volume. Não há download em ZIP pelo navegador. O estado dos jobs é em memória (reiniciar perde o andamento; uma nova exportação completa o que faltou). A estimativa de tamanho com conversão para MP3 é aproximada.
- Podcasts: não guardam posição nem velocidade por episódio; episódios não entram em playlists (expiram em 15 dias).
- Playlists: fora do escopo por ora arrastar para reordenar, playlists inteligentes e importar M3U (a exportação já gera `.m3u8`).
- Progresso do scan e "tocando agora" ficam em memória: um único worker do uvicorn.

**Concluído desde a última revisão desta lista**: clicar numa faixa com o aleatório ligado desliga o aleatório e a fila passa a ser as faixas seguintes; botão "adicionar à playlist" no player (não aparece em podcasts); `TRUSTED_PROXIES` (IP real atrás de proxy) já estava feito.
