---
title: Visão geral
description: O que é o Toca SonicAura e como as peças se encaixam.
---

O **Toca SonicAura** é uma aplicação web para gerenciar e ouvir músicas guardadas numa pasta local. Você aponta o app para a pasta; ele indexa os arquivos em segundo plano, extrai metadados e capas e deixa tudo disponível no navegador.

## O que ele faz

- **Ouvir**: streaming nativo com *seek* (cabeçalho HTTP `Range`), fila de reprodução salva no servidor, aleatório, repetir e controles na tela de bloqueio do celular.
- **Organizar**: edição de tags gravada nos arquivos (MP3, FLAC, M4A, OGG e WAV com ID3), capas, sugestões de autocompletar e organização automática de pastas com pré-visualização.
- **Limpar**: detecção de duplicatas em quatro camadas e lixeira intermediária que nunca apaga de imediato.
- **Levar com você**: playlists com duração e tamanho totais e exportação para uma pasta/pendrive, com conversão opcional para MP3.
- **Podcasts**: feeds RSS/Atom com download automático dos episódios novos.
- **Vários usuários**: cada pessoa tem suas favoritas, sua fila, seu "já ouvi" e seu histórico.

## Como as peças se encaixam

```
Navegador ──> Frontend (Next.js) ──/api/*──> Backend (FastAPI) ──> Banco (SQLite ou PostgreSQL)
                                                    └──> Pasta de músicas, lixeira, capas, podcasts, exportações
```

O navegador conversa só com o frontend; o Next repassa `/api/*` ao backend. Por isso não há CORS e o `<audio>` envia o cookie de sessão sozinho.

## Requisitos

- Python 3.11 ou mais novo (desenvolvido com 3.13) e Node.js para o frontend.
- `ffmpeg` e `libchromaprint` para o fingerprint acústico, a conversão de MP3 na exportação e a identificação pelo som (a imagem Docker já traz os dois).
- Docker e Docker Compose são opcionais.
- SQLite funciona sem configurar nada; PostgreSQL 16 é suportado trocando a `DATABASE_URL`.
