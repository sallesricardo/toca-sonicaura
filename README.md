# Toca SonicAura

Aplicação web para gerenciar e ouvir músicas armazenadas em um diretório local, com streaming de áudio nativo, edição de metadados, extração de capas, detecção de duplicatas, organização automática de arquivos e lixeira intermediária segura.

**Nome do projeto:** *Toca SonicAura* — remete ao ato de tocar ("Toca") e à ideia de um abrigo/ambiente de som ("SonicAura").

**Slug sugerido para repositório:** `toca-sonicaura` ou `sonicaura`

---

## Visão Geral

O usuário aponta o app para uma pasta de músicas local. O sistema indexa os arquivos recursivamente em segundo plano, extrai metadados e capas, permite ouvir as músicas diretamente pelo navegador com suporte a *seek* (HTTP `Range`), detecta duplicatas por hash e impressão digital acústica, edita tags gravando nos arquivos e organiza pastas de maneira automatizada e segura com lixeira intermediária.

---

## Documentação
[https://toca-sonicaura-docs.onrender.com](https://toca-sonicaura-docs.onrender.com)

---

## Status de Desenvolvimento das Funcionalidades

### Estrutura e Autenticação
- [x] Arquitetura de banco abstrato: SQLite por padrão, alternável para PostgreSQL via `DATABASE_URL` (SQLAlchemy 2.0 + Alembic).
- [x] Configuração centralizada de ambiente via `.env` (`pydantic-settings`).
- [x] Autenticação de usuários via JWT (registro, login e `/api/auth/me`) com senhas hasheadas em `bcrypt`.
- [x] Endpoints completos de catálogo (`tracks`, `artists`, `albums`, `stats`) com filtros, ordenação e total em `X-Total-Count`.
- [x] Auditoria de logins e ações administrativas (`GET /api/audit`) e proteção opcional das rotas que alteram dados.

### Indexação e Streaming
- [x] Scan recursivo básico com extração de metadados via `mutagen` (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`) e fallback inteligente.
- [x] Streaming de áudio nativo com suporte a cabeçalho HTTP `Range` (seek).
- [x] Processamento assíncrono em background com endpoint de progresso (`GET /api/scan/status`).
- [x] Scan incremental (`mtime` + tamanho) e detecção de arquivos órfãos (`is_missing`).
- [x] Extração e cache de capas de álbuns (`GET /api/albums/:id/cover`), embutidas ou externas (`cover.jpg`, `folder.jpg`…).

### Duplicatas e Qualidade
- [x] Detecção em 4 camadas: nome+tamanho, hash parcial (início/fim), hash completo e fingerprint acústico (`chromaprint`).
- [x] Heurística de sugestão de original vs duplicata (sem perdas > bitrate > metadados > tamanho > mais antiga).
- [x] Resolução interativa de duplicatas pelo usuário (manter, inverter ou ignorar falso positivo), com a seção "Duplicatas" das Configurações (engrenagem) no frontend.

### Metadados e Organização
- [x] Edição de metadados com gravação física nos arquivos de áudio (MP3, FLAC, M4A, OGG e WAV com ID3), pela interface ou por `PATCH /api/tracks/{id}/metadata`.
- [x] Sugestão de autocompletar para artistas e álbuns existentes (`GET /api/suggestions`, sem acentos e tolerante a erros de digitação).
- [x] Organização automática de arquivos com regras configuráveis, sanitização de caminhos e pré-visualização obrigatória (`dry_run` + `plan_hash`); seção "Organizar" das Configurações.

### Segurança e Interface
- [x] Lixeira intermediária com `shutil.move` (suporte a diferentes partições/discos), restauração que nunca sobrescreve e exclusão definitiva; seção "Lixeira" das Configurações.
- [x] Frontend SPA completa em Next.js (React + TypeScript), responsiva:
  - **Tela de login antes de tudo**: sem sessão nada do app é montado e a API devolve 401. Sessão expirada ou conta desativada levam de volta ao login.
  - **Favoritas**: coração em cada faixa, no player e nas playlists, atalho **F**, e a aba **Favoritas** (depois de Playlists) só com as suas faixas. Cada usuário tem as suas (`?favoritas=true` em `GET /api/tracks`).
  - Playlists: aba própria; "Adicionar à playlist" em cada faixa e nas seleções da biblioteca; "Salvar como playlist" na fila. A lista e o cabeçalho mostram **faixas · duração · tamanho total**. **Exportar…** (administradores) copia os arquivos para uma subpasta de `EXPORT_DIR` no servidor, por exemplo um pendrive montado ali: em segundo plano, com barra de progresso e cancelamento, nomes `01 - Artista - Título.ext` (a ordem da playlist vale em aparelhos que listam por nome, caracteres proibidos no FAT são trocados), arquivo `.m3u8` opcional, verificação de espaço livre antes de começar, e repetir a exportação só copia o que falta (mesmo nome e tamanho = pulado; nada é apagado). **Converter para MP3** (opcional, só na exportação: a biblioteca e os originais não mudam): arquivos que não são MP3 (FLAC, WAV, M4A…) viram MP3 com qualidade à escolha (128, 192, **256 kbps por padrão**, 320 ou VBR V0), mantendo tags e capa (ID3v2.3); arquivos MP3 são copiados como estão, sem recodificar. O diálogo mostra o tamanho estimado e a checagem de espaço usa essa estimativa. Precisa do `ffmpeg` no servidor (já vem na imagem Docker) e demora mais que copiar. Uma exportação por vez; a pessoa só escolhe a subpasta (nunca um caminho livre do servidor).
  - Tocando em outro dispositivo (ex.: o celular) aparece numa faixa acima do player, com "Continuar aqui".
  - Player: título da aba com música e artista, controles na tela de bloqueio (Media Session) e avanço automático feito no próprio evento de fim da faixa (funciona com a tela bloqueada).
  - Biblioteca com visões **Faixas / Artistas / Álbuns**, busca sem acentos (coluna normalizada no banco), filtros (gênero, ano, formato), ordenação e "Carregar mais".
  - **Ações em massa** com barra de progresso: **editar metadados** (artista, álbum, artista do álbum, gênero e ano, gravados em cada arquivo; dá para selecionar todas as faixas do filtro), mover para a lixeira, restaurar/excluir da lixeira, tocar a seguir e adicionar à fila.
  - Na lista de faixas, cada linha mostra só o **favoritar** e um menu de **três pontinhos** (adicionar à fila ou à playlist, editar metadados, **informações do arquivo**, **licença e origem** (admin), mover para a lixeira), navegável pelo teclado (setas, Esc).
  - Player com **fila de reprodução** (persistente: ao recarregar a página ela volta pausada, na posição em que você parou), aleatório, repetir (fila/uma), mudo e volume persistente. Botão **+ playlist** ao lado do coração adiciona a faixa que está tocando a uma playlist (não aparece em episódios de podcast).
  - **Atalhos de teclado** (pressione `?` na interface): `Espaço` toca/pausa, `←/→` busca (±5 s; com `Shift` ±30 s), `Shift+↑/↓` volume, `M` mudo, `N`/`P` próxima/anterior, `S` aleatório, `R` repetir, `Q` fila, `/` busca.
  - **Estado na URL**: aba, seção de Configurações e busca/filtros/ordem da biblioteca ficam na URL (`?aba=playlists`, `?q=halo&genero=Rock`…); recarregar a página, o botão "voltar" e links mantêm a tela.
  - **Estatísticas (admin)**: em Configurações › Estatísticas, cartões com a biblioteca (arquivos, espaço, duração, bitrate médio, artistas, álbuns), situação dos arquivos (ausentes, lixeira, duplicatas, licenças), armazenamento (lixeira, capas, banco, disco), uso (usuários, reproduções nos últimos 7/30 dias, playlists, favoritas), formatos, décadas, gêneros, artistas, mais tocadas, último scan e a contagem de registros de cada tabela do banco.
  - **Fila independente da lista**: ao tocar uma faixa da biblioteca (ou das favoritas), a fila recebe essa faixa e as 30 seguintes, na ordem da lista na tela; quando restam menos de 30 a seguir, o app busca mais 20 por vez no servidor (com "repetir tudo", a lista recomeça do início) e guarda as últimas 30 já tocadas para você voltar. Clicar numa faixa que não é a próxima recomeça a fila a partir dela; clicar na próxima só avança. Carregar mais páginas da lista não mexe na fila. "Limpar o que vem depois" esvazia a fila e para o reabastecimento. Playlists e álbuns entram inteiros. A origem (filtros, ordem e até onde a fila foi) é guardada com a fila (`user_queues.source`).
  - **Aleatório como fila real**: com uma faixa tocando, ligar o aleatório (`S`) embaralha a fila, com a faixa atual no topo. **Com a reprodução pausada (ou parada)**, ligar o aleatório descarta a fila e cria uma nova só com faixas sorteadas: 31 itens, a primeira já carregada (pausada, é só dar play); o sorteio usa a última lista exibida (busca/filtros da Biblioteca ou Favoritas) ou a biblioteca toda. A fila aleatória segue as mesmas regras da sequencial: o servidor sorteia +20 quando restam menos de 30 a seguir, sem repetir as que já estão na fila, e guarda as últimas 30 já tocadas (a origem fica em `user_queues.source`). A fila aparece na aba Fila, dá para reordenar e "anterior" volta de verdade. Playlists e álbuns são embaralhados só entre as próprias faixas. Desligar o aleatório deixa a fila como está. **Clicar numa faixa (ou episódio) para tocar com o aleatório ligado desliga o aleatório** e a fila passa a ser a faixa clicada seguida das próximas da lista.
  - **Fila no servidor e aba Fila**: com login, a fila (ordem, faixa atual, posição, aleatório e repetir) é de cada usuário e fica no banco (`user_queues`), então volta igual em outro dispositivo; grava 1,5 s depois de cada mudança, a cada 15 s tocando e ao fechar a página. Sem login (`AUTH_REQUIRED=false`) continua só no navegador. A aba **Fila** (depois de Biblioteca) mostra a fila inteira com a barra de ações fixa ao rolar, acompanha a faixa que está tocando (dá para desligar) e permite mudar a ordem arrastando ou com ↑ ↓, remover faixas, limpar o que vem depois e salvar como playlist.
  - **Podcasts**: na aba **Podcasts** um administrador cadastra a URL de um feed (RSS/Atom). Ao cadastrar, só o **episódio mais recente** é baixado; os demais ficam listados e baixam **sob demanda** (botão *Baixar*, para qualquer usuário). A cada `PODCASTS_CHECK_INTERVAL_MINUTES` o feed é consultado (com ETag/`If-Modified-Since`) e os episódios novos baixam sozinhos (se forem de dentro do prazo de retenção). Os arquivos são **apagados `PODCASTS_RETENTION_DAYS` dias (15) depois do download**; o episódio continua na lista e pode ser baixado de novo (a mesma faixa volta, com favoritos e playlists). Cada usuário tem o seu **"já ouvi"**: marcado ao terminar de tocar ou à mão (✓), com a contagem de não ouvidos por podcast. Episódios são faixas (`tracks.kind = 'podcast'`): tocam, entram na fila, em playlists e favoritos, mas ficam fora da Biblioteca, das contagens, da organização e das duplicatas. Ficam em `PODCASTS_DIR` (padrão `data/podcasts`, fora do `MUSIC_DIR`). Segurança: endereços locais/privados (e redirecionamentos para eles) são recusados (`PODCASTS_ALLOW_PRIVATE_HOSTS`), com limite de tamanho por episódio e de 10 MB por feed.
  - Cabeçalho: abas **Biblioteca**, **Fila**, **Playlists**, **Podcasts**, **Favoritas** e **Créditos**; ao final ficam a ajuda, o usuário/Sair e a engrenagem. Ícone de engrenagem (**Configurações**): administradores veem **Escanear**, **Lixeira**, **Organizar**, **Duplicatas**, **Licenças**, **Atividade** (log de todos, com exportação e limpeza) e **Usuários** (criar, papel, ativar/desativar, redefinir senha, excluir, com a última atividade de cada um). Usuários comuns veem só **Atividade** (apenas as próprias ações) e **Usuários** (apenas a própria conta, para trocar a senha informando a atual),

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

> O progresso ao vivo do scan fica na memória do processo (e é gravado no banco em `scan_runs`, então sobrevive a reinícios): rode o uvicorn com um único worker (o padrão). O "tocando agora" também é em memória.
> Se você já tem um banco, rode `alembic upgrade head` para criar as colunas `mtime`, `bitrate` e `is_missing`.

### Frontend (Next.js)

```bash
cd frontend
cp .env.example .env.local   # BACKEND_URL=http://localhost:8000 (destino do proxy /api/*)
npm install
npm run dev
```

Abra `http://localhost:3000`, abra a engrenagem (**Configurações** › **Escanear** › **Escanear biblioteca**) e toque uma faixa.

### Com Docker

```bash
# MUSIC_HOST_DIR = pasta de músicas no seu computador (padrão: ./musicas)
MUSIC_HOST_DIR=/caminho/das/suas/musicas docker compose up --build
```

Frontend em `http://localhost:3000`; o backend não é publicado (o frontend repassa `/api/*` para ele; para ver `/docs`, publique a porta `8000:8000` no `docker-compose.yml`). O banco fica em
`./data/backend` e a lixeira em `./data/trash`. A imagem do backend instala o `uv` pelo PyPI
(não depende do `ghcr.io`) e traz `ffmpeg` e `libchromaprint` para o fingerprint acústico.

---

## Testes e CI

```bash
# Backend (SQLite temporário; precisa de ffmpeg no sistema)
cd backend && uv run pytest -q
# ...contra PostgreSQL (o banco informado é RECRIADO do zero, use um banco descartável):
TEST_DATABASE_URL=postgresql+psycopg://user:senha@localhost:5432/teste uv run pytest -q

# Frontend
cd frontend && npm run lint && npx tsc --noEmit

# Ponta a ponta, em navegador real (sobe backend + frontend de teste sozinho)
cd e2e && npm install && npx playwright install chromium && npx playwright test
```

Os testes E2E usam um banco e uma pasta de músicas temporários (nunca o seu `data/`) e rodam um de cada vez.
O workflow `.github/workflows/ci.yml` roda tudo isso a cada push/PR: backend em SQLite e PostgreSQL
(com `alembic check`), lint/tipos/build do frontend, E2E e o build das imagens Docker.

---

## Variáveis de Ambiente (`.env`)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `DATABASE_URL` | `sqlite:///./data/catalog.db` | String de conexão SQLAlchemy. Para PostgreSQL use, por exemplo, `postgresql+psycopg://usuario:senha@host:5432/banco` e rode `alembic upgrade head` (o driver, psycopg 3, já vem nas dependências; `postgresql://` e `postgres://` também funcionam e são convertidos para `+psycopg`). |
| `MUSIC_DIR` | `./musicas` | Diretório raiz da sua biblioteca de músicas. |
| `TRASH_DIR` | `./trash` | Diretório da lixeira intermediária. |
| `EXPORT_DIR` | `./data/export` | Raiz das exportações de playlist. Para copiar para um pendrive, monte-o dentro dela (no Docker, um volume como `/media/pendrive:/app/data/export/pendrive`) ou aponte `EXPORT_DIR` para o ponto de montagem. Só subpastas dela podem ser usadas como destino. |
| `COVERS_DIR` | `./data/covers` | Diretório de cache para capas extraídas. |
| `PORT` | `8000` | Porta do servidor backend. |
| `DEBUG` | `false` | Ativa recarregamento automático e logs detalhados. |
| `ORGANIZE_TEMPLATE` | `{Artista}/{Álbum}/{Número} - {Título}.{ext}` | Regra padrão da organização. Campos: `{Artista}` (do álbum), `{ArtistaFaixa}`, `{Álbum}`, `{Número}`, `{Título}`, `{Ano}`, `{Gênero}`, `{ext}`. |
| `ENABLE_FINGERPRINT` | `true` | Liga a camada 4 (fingerprint acústico; CPU intensiva). Exige `libchromaprint` e `ffmpeg` no sistema; se faltarem, a camada é pulada. |
| `MUSICBRAINZ_ENABLED` | `false` | Liga "Buscar no MusicBrainz" no menu da faixa (só admin): sugere artista, álbum, ano, nº da faixa, gênero e capa a partir da base aberta MusicBrainz / Cover Art Archive. **Envia título, artista, álbum e duração da faixa consultada a esses serviços**; por isso vem desligado. Nada é gravado sem o admin escolher os campos. |
| `MUSICBRAINZ_CONTACT` | (vazio) | E-mail ou site de contato, obrigatório quando ligado: o MusicBrainz exige que o app se identifique no `User-Agent`. As consultas respeitam o limite de 1 por segundo e ficam em cache por 24 h na memória. |
| `ACOUSTID_API_KEY` | (vazio) | Liga "Identificar pelo som" no diálogo do MusicBrainz (precisa de `MUSICBRAINZ_ENABLED`, `libchromaprint`/`fpcalc` e `ffmpeg`). Chave de aplicação gratuita em <https://acoustid.org/new-application>. Envia a **impressão sonora** da faixa (não o áudio) ao AcoustID; serve para arquivos sem tags. |
| `LRCLIB_ENABLED` | `false` | Liga "Letra" no menu da faixa (qualquer usuário): busca a letra no [LRCLIB](https://lrclib.net) (aberto, sem chave) e guarda no banco (`track_lyrics`). **Envia título, artista, álbum e duração** da faixa ao LRCLIB. Usa o `MUSICBRAINZ_CONTACT` no `User-Agent`. |
| `LRCLIB_URL` | endereço oficial | Só para apontar a outro servidor. |
| `MUSICBRAINZ_URL` / `COVERART_URL` | endereços oficiais | Só para apontar a outro servidor (espelho próprio ou testes). |
| `ALLOW_SCAN_OUTSIDE_MUSIC_DIR` | `false` | Por segurança, `POST /api/scan` só aceita `MUSIC_DIR` (ou subpastas). `true` libera qualquer pasta. O botão da interface sempre escaneia `MUSIC_DIR`. |
| `TRUSTED_PROXIES` | _(vazio)_ | IPs/CIDRs de proxies reversos confiáveis (ex.: `172.18.0.0/16`). Só deles o `X-Forwarded-For` é usado para o IP do cliente na auditoria e no limite de login. |
| `FINGERPRINT_WORKERS` | `4` | Threads para calcular fingerprints (a 1ª análise de ~5000 faixas leva alguns minutos; as seguintes reaproveitam o cache). |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Origens permitidas no CORS, separadas por vírgula. |
| `AUTH_REQUIRED` | `true` | **Login obrigatório para tudo**: sem entrar, o app só mostra a tela de login e a API recusa (401) qualquer chamada, exceto `/api/health`, login e cadastro. Com `false` volta ao modo antigo (login opcional). |
| `AUTH_REQUIRED_FOR_CHANGES` | `false` | Só vale com `AUTH_REQUIRED=false`: rotas que alteram dados e o log de atividade exigem login; leitura e streaming ficam abertos. |
| `ALLOW_REGISTRATION` | _(vazio = automático)_ | `true`/`false` força o cadastro aberto/fechado. Automático: com login obrigatório só a **primeira conta** (a do administrador) se cadastra sozinha; as demais são criadas em Admin → Usuários. Sem login obrigatório o cadastro é livre. |
| `SECRET_KEY` | _(gerada)_ | Segredo do JWT. Sem valor, uma chave aleatória é criada uma vez e guardada em `SECRET_KEY_FILE` (padrão `./data/secret_key`, no volume `data/`): **mantenha esse arquivo** ou os logins caem. Para usar a sua: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `SECRET_KEY_FILE` | `./data/secret_key` | Onde guardar a chave gerada automaticamente. |
| `MEDIA_TOKEN_EXPIRE_MINUTES` | `1440` | Validade do token de mídia (só para clientes de API; o navegador usa o cookie). |
| `SESSION_COOKIE_NAME` / `SESSION_COOKIE_SECURE` | `sonicaura_session` / `false` | Cookie de sessão do navegador (`httpOnly`, `SameSite=Lax`). Atrás de HTTPS, use `SESSION_COOKIE_SECURE=true`. |
| `PODCASTS_DIR` | `./data/podcasts` | Onde os episódios baixados ficam (fora do `MUSIC_DIR`: o scan e a organização nunca mexem neles). No Docker já está no volume `data/`. |
| `PODCASTS_ENABLED` | `true` | Liga a checagem automática dos feeds (uma rodada por minuto, só para os vencidos) e a retomada de downloads interrompidos. Com `false`, cadastrar, checar e baixar à mão continuam funcionando. |
| `PODCASTS_CHECK_INTERVAL_MINUTES` | `60` | De quanto em quanto tempo cada feed é consultado. |
| `PODCASTS_RETENTION_DAYS` | `15` | Dias que um episódio baixado fica no disco (contados do download); `0` guarda para sempre. |
| `PODCASTS_MAX_EPISODE_MB` | `500` | Tamanho máximo de um episódio; acima disso o download falha. |
| `PODCASTS_ALLOW_PRIVATE_HOSTS` | `false` | Permite feeds e áudios em endereços locais/privados (`localhost`, `192.168.x.x`…). Por segurança vem desligado: sem isso, quem cadastra um feed poderia fazer o servidor acessar a sua rede interna. |
| `AUDIT_PLAY_RETENTION_DAYS` / `AUDIT_RETENTION_DAYS` | `90` / `365` | Retenção do log de atividade: "começou a ouvir" e as demais ações. Apagado ao iniciar e a cada 24 h; `0` guarda para sempre. |
| `LOGIN_MAX_ATTEMPTS` / `LOGIN_WINDOW_SECONDS` | `5` / `300` | Falhas de login permitidas por IP+usuário na janela; depois, `429` com `Retry-After`. `0` desliga. |

**Sessão e proxy.** O navegador só conversa com o frontend: o Next repassa `/api/*` ao backend (`rewrites`, destino em `BACKEND_URL`, **gravado no build**), então não há CORS e o `<audio>`/`<img>` enviam o cookie sozinhos. O token de sessão fica num cookie `httpOnly` (o JavaScript não o lê; nada no `localStorage`). Chamadas que alteram dados feitas só com o cookie precisam do cabeçalho `X-Requested-With: sonicaura` (proteção CSRF, além de `SameSite=Lax`); com `Authorization: Bearer` não precisa. Trocar ou redefinir a senha **revoga todas as sessões e tokens anteriores** daquela conta (`users.token_version`, claim `ver` no JWT); quem trocou a própria senha segue logado neste navegador com um cookie novo. Sair apaga o cookie do navegador, mas um token copiado continua válido até expirar (7 dias) ou até a senha mudar; desativar/excluir a conta tem efeito imediato.

**IP do cliente atrás do proxy.** Como o backend vê o servidor Next como origem, o IP gravado na atividade e usado no limite de login seria o do Next. Se houver um proxy reverso na frente (Caddy, nginx…) que envie `X-Forwarded-For`, o Next o repassa; informe em `TRUSTED_PROXIES` o endereço/rede do servidor Next (ex.: `172.18.0.0/16` no Docker) para o backend confiar nele.

---

## Endpoints Principais

| Método | Caminho | Descrição |
|--------|---------|-----------|
| `POST` | `/api/auth/login` | Autenticação: devolve o token JWT e grava a sessão num cookie `httpOnly` (o navegador usa o cookie; clientes de API podem usar `Authorization: Bearer`) |
| `POST` | `/api/auth/logout` | Apaga o cookie de sessão |
| `GET` | `/api/auth/me` | Retorna dados do usuário autenticado |
| `GET` | `/api/musicbrainz/tracks/{id}` | (admin, MusicBrainz ligado) Candidatos para a faixa (título, artista, álbum, ano, nº, gênero, duração, pontuação); só sugere |
| `GET` | `/api/musicbrainz/tracks/{id}/acoustid` | (admin, AcoustID ligado) Identifica a faixa pela impressão sonora (calcula e guarda a impressão se faltar) e devolve candidatos no mesmo formato |
| `POST` | `/api/musicbrainz/tracks/{id}/cover` | (admin) Usa a capa frontal do lançamento escolhido (`release_id`) como capa do álbum da faixa |
| `GET` | `/api/tracks/{id}/lyrics` | Letra já guardada (`disponivel: false` se não houver) |
| `POST` | `/api/tracks/{id}/lyrics/fetch` | (login, LRCLIB ligado) Busca no LRCLIB e guarda; 404 se não houver |
| `DELETE` | `/api/tracks/{id}/lyrics` | (admin) Remove a letra guardada |
| `POST` | `/api/scan/licenses` | (admin) Relê só a licença/origem das tags de todas as faixas já indexadas, em background (acompanhe em `/api/scan/status`, `kind: "licenses"`); não troca licença já definida |
| `POST` | `/api/scan` | Dispara o scan incremental em background (202 + id da tarefa; 409 se já houver um rodando) |. (admin) Também lê copyright/licença/link de origem das tags e guarda em `licenca_arquivo`; só associa uma licença cadastrada se a faixa ainda não tiver uma
| `GET` | `/api/scan/status` | Progresso do scan: `state`, `total`, `processed`, `added`, `updated`, `unchanged`, `missing`, erros |
| `GET` | `/api/tracks` | Lista faixas: `q` (título, artista, álbum), `artista_id`, `album_id`, `genero`, `ano`, `formato`, `sort` (`artista`, `titulo`, `album`, `ano`, `duracao`, `adicionada`, `tocadas`, `recentes`), `order`, `skip`, `limit`. Total no header `X-Total-Count` |
| `GET` | `/api/tracks?ids=1,2,3` | Busca faixas por id (até 200 por chamada; ids que não existem mais são ignorados). Usado para restaurar a fila |
| `GET` | `/api/artists` | Artistas com total de álbuns e faixas (`q`, `sort`, `skip`, `limit`; total em `X-Total-Count`) |
| `GET` | `/api/albums` | Álbuns com faixas, duração e capa (`q`, `artista_id`, `sort`, `skip`, `limit`; total em `X-Total-Count`) |
| `GET` | `/api/stats` | Totais da biblioteca e valores disponíveis para filtros (formatos, gêneros, anos) |
| `PUT` | `/api/now-playing` | Dispositivo informa o que toca (`device_id`, `track_id`, `play_id`, `playing`, `position`); a reprodução (`track_played` na atividade e a contagem de execuções) é gravada **uma vez por `play_id`, quando faltam 20 s para a faixa acabar**; faixas com menos de 20 s contam ao começar e com menos de 40 s, aos 20 s (a posição vem dos batimentos de 5 s do player) |
| `GET` | `/api/now-playing` | O que os outros dispositivos tocam agora (`exclude` = seu `device_id`) |
| `GET` | `/api/auth/media-token` | (para clientes de API; o app web não usa mais, o cookie vale para `<audio>`/`<img>`) Token de escopo restrito (só áudio e capas, só GET) para usar em `?token=` nas URLs de `/api/stream/{id}` e `/api/albums/{id}/cover`, já que `<audio>` e `<img>` não enviam o cabeçalho `Authorization`. Não vale para nenhuma outra rota |
| `GET` | `/api/favorites/ids` | Ids das favoritas de quem está logado (cada usuário tem as suas) |
| `PUT` / `DELETE` | `/api/favorites/{track_id}` | Marca / desmarca como favorita (repetir não faz mal) |
| `GET` / `POST` | `/api/users` | Só admin: lista (com `last_activity`, a última ação no log de atividade) e cria usuários (`username`, `password` ≥ 8, `role` = `admin` ou `user`) |
| `PATCH` / `DELETE` | `/api/users/{id}` | Só admin: muda `role`, `is_active` ou `password`; exclui. Sempre precisa restar um admin ativo |
| `GET` | `/api/playlists` | Playlists com total de faixas, duração, **tamanho total** (bytes) e capa |
| `GET` | `/api/playlists/export-info` | (permissão de biblioteca) raiz das exportações (`EXPORT_DIR`), espaço livre e as pastas que já existem nela |
| `POST` | `/api/playlists/{id}/export` | (permissão de biblioteca) copia a playlist para `EXPORT_DIR/<subpasta>` em segundo plano (`{subpasta, numerar, m3u, converter, qualidade}`; `qualidade` = `128`/`192`/`256`/`320`/`v0`; `503` se `converter` sem ffmpeg); `409` se faltar espaço ou já houver exportação rodando; devolve o job (202) |
| `GET` / `POST` | `/api/playlists/exports/{job_id}` / `…/cancel` | Progresso (`state`, `processed/total`, `copiadas`, `convertidas`, `ignoradas`, `erros`) / cancela depois do arquivo atual |
| `POST` | `/api/playlists` | Cria (`nome` único, `descricao`) |
| `GET` / `PATCH` / `DELETE` | `/api/playlists/{id}` | Abre (faixas em ordem), renomeia ou apaga (as músicas ficam na biblioteca) |
| `POST` | `/api/playlists/{id}/tracks` | Acrescenta `track_ids` ao final (ignora repetidas, a menos que `skip_existing=false`) |
| `DELETE` | `/api/playlists/{id}/entries/{entry_id}` | Remove uma faixa da playlist |
| `PUT` | `/api/playlists/{id}/order` | Nova ordem: `entry_ids` com todas as faixas visíveis |
| `GET` | `/api/audit` | Log de auditoria (`action`, `q`, `skip`, `limit`): logins, cadastros, scans, edições, lixeira, duplicatas e organização |
| `GET` | `/api/audit/summary` | (admin) Total, mais antigo/novo, contagem por ação e prazos de retenção |
| `GET` | `/api/audit/export` | (admin) Baixa o log em `formato=csv` (UTF-8 com BOM, células neutralizadas contra injeção de fórmula) ou `json`; aceita `action` e `q` |
| `POST` | `/api/audit/purge` | (admin) Apaga registros mais antigos que `older_than_days` (`scope`: `plays` ou `all`); `dry_run` (padrão) só conta |
| `GET` | `/api/health` | Estado da API e se o login é exigido / cadastro aberto |
| `GET` | `/api/stream/{id}` | Streaming de áudio da faixa com suporte a seek (`Range`) |
| `GET` | `/api/albums/{id}/cover` | Retorna a capa do álbum em cache |
| `PUT` | `/api/albums/{id}/cover` | Troca a capa: corpo = imagem JPEG, PNG ou WebP (até 5 MB). Só altera o cache do app; um novo scan não a sobrescreve |
| `DELETE` | `/api/albums/{id}/cover` | Remove a capa; o próximo scan volta a procurar a embutida ou a da pasta |
| `GET` | `/api/duplicates` | Lista grupos de duplicatas pendentes (recomendada + duplicatas) |
| `POST` | `/api/duplicates/detect` | Reanalisa duplicatas em background, sem reescanear o disco |
| `POST` | `/api/duplicates/{id}/resolve` | Resolve a duplicata `{id}` com `{"action": "keep" \| "invert" \| "ignore"}`; `keep`/`invert` movem o arquivo descartado para a lixeira |
| `GET` | `/api/tracks/{id}/info` | Tudo o que se sabe do arquivo: etiquetas, arquivo, estado atual no disco (existe, mudou desde o scan, taxa de amostragem, canais), hashes, duplicata, capa, favorita, playlists e reproduções (tabela `track_plays`, uma linha por reprodução, independente da retenção da auditoria; usuário comum vê as próprias, admin as de todos) |
| `PATCH` | `/api/tracks/{id}/license` | (admin) Define `licenca_id`, `url_origem` (link de onde foi baixada, só http/https) e `editavel`. Dados só do catálogo: nada é gravado no arquivo de áudio |
| `GET` | `/api/licenses` | Lista as licenças (com `em_uso`); qualquer usuário logado |
| `POST` / `PATCH` / `DELETE` | `/api/licenses[/{id}]` | (admin) Cadastra, edita e exclui licenças (nome, link e texto de exibição); excluir uma licença em uso devolve 409 |
| `GET` | `/api/credits` | Créditos (título, autor, fonte e licença) das faixas licenciadas, para a aba **Créditos** e o `.txt` de atribuição; qualquer usuário logado |
| `GET` | `/api/admin/stats` | (admin) Estatísticas para a tela **Configurações › Estatísticas**: arquivos, espaço ocupado, duração, formatos, décadas, gêneros e artistas mais comuns, uso de disco (músicas, lixeira, capas, banco, espaço livre), registros por tabela do banco, usuários e reproduções, mais tocadas e último scan; só leitura |
| `GET` / `POST` | `/api/podcasts` | Lista os podcasts (com contagem de episódios, baixados, baixando e **não ouvidos** de quem pergunta) / (admin) cadastra um feed: lê os episódios e baixa só o mais recente |
| `PATCH` / `DELETE` | `/api/podcasts/{id}` | (admin) pausa/retoma a checagem automática / remove o feed, os episódios e os arquivos |
| `POST` | `/api/podcasts/{id}/check` | (admin) consulta o feed agora; devolve `{novos, erro}` |
| `GET` | `/api/podcasts/{id}/episodes` | Episódios do mais novo ao mais antigo (`skip`, `limit`; total em `X-Total-Count`), com `status` (`disponivel`, `baixando`, `baixado`, `erro`, `removido`), `ouvido`, `expira_em` e a `track` quando baixado |
| `POST` | `/api/podcasts/episodes/{id}/download` | Baixa um episódio sob demanda (segue em segundo plano; qualquer usuário logado) |
| `PUT` / `DELETE` | `/api/podcasts/episodes/{id}/listened` | Marca / desmarca como ouvido, só para quem está logado |
| `PUT` | `/api/podcasts/tracks/{track_id}/listened` | Para o player: marca como ouvido o episódio dessa faixa (sem efeito em músicas) |
| `GET` | `/api/podcasts/{id}/cover` | Capa do podcast (da imagem do feed) |
| `GET` / `PUT` | `/api/queue` | Fila de reprodução de quem está logado (`ids` até 1000, `index`, `position`, `shuffle`, `repeat`, `source`); `PUT` substitui, a última gravação vence; ids de faixas que sumiram são descartados ao restaurar |
| `POST` | `/api/tracks/random` | Sorteia até 200 faixas ativas com os mesmos filtros da lista (`q`, `artista_id`, `album_id`, `genero`, `ano`, `formato`, `favoritas`), sem as de `exclude` (até 1500 ids); alimenta o modo aleatório |
| `POST` | `/api/tracks/bulk-license` | (admin) Aplica a mesma licença e/ou `editavel` a até 200 faixas (`licenca_id: null` remove); só catálogo, nenhum arquivo é alterado |

> **Faixas não editáveis:** com `editavel = false`, `PATCH /api/tracks/{id}/metadata` devolve 403 e a edição em lote lista a faixa em `failed`. O menu de três pontinhos mostra "Editar metadados" desabilitado. A migração cadastra CC0, domínio público e as CC 4.0 (BY, BY-SA, BY-NC, BY-NC-SA, BY-ND, BY-NC-ND) com link e texto de exibição.
| `POST` | `/api/tracks/bulk-metadata` | Aplica os mesmos metadados (`artista`, `album`, `album_artista`, `genero`, `ano`; `null`/`""` apaga) a até 200 faixas (`ids`). Cada faixa é gravada de forma independente; falhas vêm em `failed`. Recusado durante um scan |
| `PATCH` | `/api/tracks/{id}/metadata` | Atualiza metadados no banco e grava no arquivo físico (só os campos enviados; `null`/`""` apaga a tag) |
| `GET` | `/api/suggestions?q=&tipo=` | Sugestões de artistas/álbuns já existentes (`tipo`: `artista`, `album` ou `todos`) |
| `POST` | `/api/organize?dry_run=` | Organiza arquivos pelo template. `dry_run=true` (padrão) só simula e devolve um `plan_hash`; `dry_run=false` exige esse `plan_hash` e recusa (409) se algo mudou desde a pré-visualização |
| `DELETE` | `/api/tracks/{id}` | Move faixa para a lixeira intermediária |
> **Permissões:** `/api/trash`, `/api/organize` e `/api/duplicates` (todas as rotas) exigem a permissão `library.manage` (papel admin) quando há login obrigatório; `GET /api/audit` devolve só as ações do próprio usuário para quem não é admin; `POST /api/users/me/password` (`current_password`, `new_password`) é liberado a qualquer usuário logado.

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
- **Fase 6:** Interface web completa, fila e atalhos, auditoria e polimento. ✅
- **Próximos passos:** veja a seção 9 do `PLANEJAMENTO.md` (segurança, CI, escala e novas funcionalidades).

---

## Licença

Este projeto está sob a licença MIT.
