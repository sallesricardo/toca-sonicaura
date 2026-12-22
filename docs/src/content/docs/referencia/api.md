---
title: API REST
description: Os endpoints principais. A referência interativa completa fica em /docs no backend.
---

:::tip
Com o backend rodando, `http://localhost:8000/docs` (Swagger) lista **todas** as rotas com esquemas e permite testar. Esta página é um resumo.
:::

Convenções:

- Listas paginam com `skip` e `limit` e devolvem o total no cabeçalho `X-Total-Count`.
- Com login obrigatório, toda rota exige sessão (cookie) ou `Authorization: Bearer`; rotas que alteram dados com cookie exigem `X-Requested-With: sonicaura`.
- Erros de regra de negócio: `422` (inválido), `409` (conflito), `404` (não existe), `503` (serviço indisponível, ex.: sem ffmpeg).
- Rotas marcadas **(admin)** exigem o papel de administrador.

| Método | Caminho | Descrição |
|---|---|---|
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
| `POST` | `/api/scan` | Dispara o scan incremental em background (202 + id da tarefa; 409 se já houver um rodando) |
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
| `POST` | `/api/tracks/bulk-metadata` | Aplica os mesmos metadados (`artista`, `album`, `album_artista`, `genero`, `ano`; `null`/`""` apaga) a até 200 faixas (`ids`). Cada faixa é gravada de forma independente; falhas vêm em `failed`. Recusado durante um scan |
| `PATCH` | `/api/tracks/{id}/metadata` | Atualiza metadados no banco e grava no arquivo físico (só os campos enviados; `null`/`""` apaga a tag) |
| `GET` | `/api/suggestions?q=&tipo=` | Sugestões de artistas/álbuns já existentes (`tipo`: `artista`, `album` ou `todos`) |
| `POST` | `/api/organize?dry_run=` | Organiza arquivos pelo template. `dry_run=true` (padrão) só simula e devolve um `plan_hash`; `dry_run=false` exige esse `plan_hash` e recusa (409) se algo mudou desde a pré-visualização |
| `DELETE` | `/api/tracks/{id}` | Move faixa para a lixeira intermediária |
| `GET` | `/api/trash` | Lista arquivos presentes na lixeira |
| `POST` | `/api/trash/{id}/restore` | Restaura arquivo para o caminho original |
| `DELETE` | `/api/trash/{id}` | Exclusão definitiva do disco e do banco |

:::note[Permissões]
`/api/trash`, `/api/organize` e `/api/duplicates` exigem `library.manage`. `GET /api/audit` devolve só as ações do próprio usuário a quem não é admin. `POST /api/users/me/password` (`current_password`, `new_password`) é liberado a qualquer usuário logado.
:::
