---
title: Podcasts
description: Cadastrar feeds, baixar episódios e controlar o que já foi ouvido.
---

## Cadastrar

Na aba **Podcasts**, um administrador informa a URL de um feed (RSS/Atom). No cadastro, **só o episódio mais recente é baixado**; os demais ficam listados e baixam **sob demanda** (botão *Baixar*, disponível a qualquer usuário).

## Atualização automática

A cada `PODCASTS_CHECK_INTERVAL_MINUTES` (60 por padrão) o feed é consultado, com `ETag`/`If-Modified-Since`, e os episódios novos baixam sozinhos. O admin também pode **checar agora** ou **pausar** a checagem de um feed.

## Retenção

Os arquivos são apagados **15 dias depois do download** (`PODCASTS_RETENTION_DAYS`; `0` guarda para sempre). O episódio continua na lista e pode ser baixado de novo; a mesma faixa volta, com seus favoritos.

## "Já ouvi"

Cada usuário tem o seu: marcado ao terminar de tocar ou à mão (✓). A contagem de **não ouvidos** de cada podcast é de quem está olhando.

## Detalhes

- Episódios são faixas especiais (`kind = podcast`): **não aparecem** na biblioteca de músicas, nas estatísticas nem nas buscas; tocam normalmente pela fila.
- Ficam em `PODCASTS_DIR`, fora de `MUSIC_DIR`: o scan e a organização nunca mexem neles.
- Não é possível mandar episódio para a lixeira nem para playlists.
- **Segurança**: só http/https; por padrão, só endereços públicos (`PODCASTS_ALLOW_PRIVATE_HOSTS=false`), para que um feed não faça o servidor acessar a sua rede interna; redirecionamentos são revalidados e há limite de tamanho (`PODCASTS_MAX_EPISODE_MB`, 500).
