---
title: Instalação com Docker
description: Subindo tudo com docker compose.
---

```bash
# MUSIC_HOST_DIR = pasta de músicas no seu computador (padrão: ./musicas)
MUSIC_HOST_DIR=/caminho/das/suas/musicas docker compose up --build
```

O frontend fica em `http://localhost:3000`. O backend **não é publicado**: o frontend repassa `/api/*` para ele. Para abrir `/docs`, publique a porta `8000:8000` no `docker-compose.yml`.

## Onde ficam os dados

| Conteúdo | Caminho no host |
|---|---|
| Banco, capas, podcasts, chave secreta | `./data/backend` |
| Lixeira | `./data/trash` |
| Suas músicas | `MUSIC_HOST_DIR` |

A imagem do backend instala o `uv` pelo PyPI (não depende do `ghcr.io`) e já traz `ffmpeg` e `libchromaprint`.

## Pendrive na exportação

A exportação de playlists copia para subpastas de `EXPORT_DIR`. Para chegar a um pendrive, monte-o dentro dessa pasta. No `docker-compose.yml` há um exemplo comentado:

```yaml
volumes:
  - /media/pendrive:/app/data/export/pendrive
```

## Atrás de HTTPS e proxy reverso

Use `SESSION_COOKIE_SECURE=true` e informe em `TRUSTED_PROXIES` o endereço/rede do servidor Next (ex.: `172.18.0.0/16`) para o backend registrar o IP real do cliente. Veja [Segurança](/administracao/seguranca/).
