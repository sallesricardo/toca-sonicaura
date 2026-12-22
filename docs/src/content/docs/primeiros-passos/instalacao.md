---
title: Instalação local
description: Rodando o backend e o frontend direto na sua máquina.
---

## Backend

```bash
cd backend
uv sync                 # ou: pip install -e .
cp .env.example .env    # ajuste MUSIC_DIR e o que mais precisar
alembic upgrade head    # cria/atualiza o banco
uvicorn app.main:app --reload
```

A documentação interativa da API fica em `http://localhost:8000/docs`.

:::caution[Um único worker]
O progresso do scan e o "tocando agora" ficam na memória do processo. Rode o `uvicorn` com **um** worker (o padrão).
:::

:::tip[Fingerprint acústico]
Para detectar duplicatas pela impressão sonora instale `ffmpeg` e `libchromaprint` (`apt install ffmpeg libchromaprint1`). Se faltarem, essa camada é pulada.
:::

## Frontend

```bash
cd frontend
cp .env.example .env.local   # BACKEND_URL=http://localhost:8000
npm install
npm run dev
```

Abra `http://localhost:3000`. O `BACKEND_URL` é o destino do proxy `/api/*` e é **gravado no build**: ao gerar o build de produção, defina-o antes.

## Atualizando

Depois de atualizar o código, rode sempre `alembic upgrade head` no backend: as versões novas criam colunas e tabelas (podcasts, licenças, filas, etc.).
