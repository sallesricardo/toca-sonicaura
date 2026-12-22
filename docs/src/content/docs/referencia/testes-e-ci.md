---
title: Testes e CI
description: Como rodar os testes e o que o CI executa.
---

```bash
# Backend (SQLite temporário; precisa de ffmpeg no sistema)
cd backend && uv run pytest -q

# ...contra PostgreSQL (o banco informado é RECRIADO do zero: use um descartável)
TEST_DATABASE_URL=postgresql+psycopg://user:senha@localhost:5432/teste uv run pytest -q

# Lint do backend
cd backend && uv run ruff check .

# Frontend
cd frontend && npm run lint && npx tsc --noEmit

# Ponta a ponta, em navegador real (sobe backend e frontend de teste sozinho)
cd e2e && npm install && npx playwright install chromium && npx playwright test
```

Os testes E2E usam banco e pasta de músicas temporários (nunca o seu `data/`) e rodam um de cada vez. A suíte completa leva alguns minutos.

## CI

O workflow `.github/workflows/ci.yml` roda a cada push/PR: backend em SQLite e PostgreSQL (com `alembic check`), lint/tipos/build do frontend, E2E e o build das imagens Docker.
