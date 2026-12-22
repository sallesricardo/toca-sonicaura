---
title: Variáveis de ambiente
description: Tudo o que dá para configurar no .env do backend.
---

Defina no arquivo `backend/.env` (modelo em `.env.example`) ou no ambiente do contêiner.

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

## Sessão e proxy

O navegador só conversa com o frontend: o Next repassa `/api/*` ao backend (destino em `BACKEND_URL`, **gravado no build**).

## Observações

- Alguns valores aceitam `0` para "sem limite" ou "guardar para sempre" (veja a descrição de cada um).
- Variáveis do frontend ficam em `frontend/.env.local` (hoje só `BACKEND_URL`).
