FROM python:3.13-slim

# Fingerprint acústico (camada 4 de duplicatas): chromaprint + ffmpeg para decodificar
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libchromaprint1 \
    && rm -rf /var/lib/apt/lists/*

# uv para instalar as dependências a partir do uv.lock (via PyPI: não depende do ghcr.io)
RUN pip install --no-cache-dir uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

# Aplica as migrações e sobe a API
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
