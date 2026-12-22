---
title: Segurança
description: Autenticação, sessões, proteção contra abuso e boas práticas de implantação.
---

## Autenticação

- **Login obrigatório** (`AUTH_REQUIRED=true`, padrão): sem entrar, só a tela de login existe e a API devolve 401, exceto `/api/health`, login e cadastro.
- `AUTH_REQUIRED=false` volta ao modo sem login; com `AUTH_REQUIRED_FOR_CHANGES=true`, só as rotas que alteram dados e o log exigem login.
- Senhas com `bcrypt`. O token fica num cookie `httpOnly`, `SameSite=Lax` (nada no `localStorage`). Atrás de HTTPS use `SESSION_COOKIE_SECURE=true`.
- Chamadas que alteram dados feitas só com cookie precisam do cabeçalho `X-Requested-With: sonicaura` (proteção CSRF). Com `Authorization: Bearer` não precisa.
- Clientes de API que precisam de `<audio>`/`<img>` podem usar um **token de mídia** de escopo restrito (só GET de áudio e capas, `MEDIA_TOKEN_EXPIRE_MINUTES`).

## Chave secreta

Sem `SECRET_KEY`, o app gera uma chave aleatória uma vez e guarda em `SECRET_KEY_FILE` (padrão `./data/secret_key`). **Mantenha esse arquivo** (inclua no backup) ou todos os logins caem.

## Limite de tentativas

`LOGIN_MAX_ATTEMPTS` falhas por IP+usuário em `LOGIN_WINDOW_SECONDS` (padrão 5 em 300 s) bloqueiam com `429` e `Retry-After`, registrando `login_blocked`.

## IP atrás de proxy reverso

O backend vê o servidor Next como origem. Se há Caddy/nginx na frente enviando `X-Forwarded-For`, informe o endereço/rede do servidor Next em `TRUSTED_PROXIES`. Só proxies listados são aceitos, então não dá para forjar o IP.

## Sistema de arquivos e rede

- `POST /api/scan` só aceita `MUSIC_DIR` e subpastas (`ALLOW_SCAN_OUTSIDE_MUSIC_DIR=true` libera tudo).
- Exportações só gravam em subpastas de `EXPORT_DIR`.
- Podcasts: proteção SSRF (veja [Podcasts](/guia/podcasts/)).
- Serviços externos (MusicBrainz, LRCLIB, AcoustID) vêm desligados.

## Execução

Rode o `uvicorn` com **um worker**. Para acesso pela internet, publique só o frontend, por HTTPS.
