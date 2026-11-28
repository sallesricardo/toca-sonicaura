import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import DEFAULT_SECRET_KEY, Settings, get_settings, validate_settings
from app.database import SessionLocal
from app.main import app
from app.services import ratelimit

client = TestClient(app)


@pytest.fixture(autouse=True)
def _fresh_limiter():
    ratelimit.reset_all()
    yield
    ratelimit.reset_all()


def test_stream_refuses_non_audio_files():
    """Mesmo que uma linha aponte para um arquivo qualquer, o stream não o entrega."""
    with tempfile.TemporaryDirectory() as d:
        secret = os.path.join(d, "segredo.txt")
        with open(secret, "w") as f:
            f.write("PRIVADO")
        db = SessionLocal()
        try:
            t = models.Track(titulo="x", caminho_arquivo=secret, formato="mp3")
            db.add(t)
            db.commit()
            tid = t.id
        finally:
            db.close()
        r = client.get(f"/api/stream/{tid}")
        assert r.status_code == 404 and "PRIVADO" not in r.text


def test_default_secret_key_rejected_when_protection_on():
    validate_settings(Settings(SECRET_KEY=DEFAULT_SECRET_KEY, AUTH_REQUIRED_FOR_CHANGES=False))  # ok
    validate_settings(Settings(SECRET_KEY="uma-chave-longa-e-propria", AUTH_REQUIRED_FOR_CHANGES=True))  # ok
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        validate_settings(Settings(SECRET_KEY=DEFAULT_SECRET_KEY, AUTH_REQUIRED_FOR_CHANGES=True))


def test_login_rate_limit_blocks_and_success_resets(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "LOGIN_MAX_ATTEMPTS", 3)
    user = f"rl_{uuid.uuid4().hex[:6]}"
    client.post("/api/auth/register", json={"username": user, "password": "pw123456"})

    for _ in range(3):
        assert client.post("/api/auth/login", json={"username": user, "password": "errada"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"username": user, "password": "pw123456"})
    assert blocked.status_code == 429  # nem a senha certa passa enquanto bloqueado
    assert int(blocked.headers["Retry-After"]) > 0

    actions = {i["action"] for i in client.get("/api/audit", params={"q": user}).json()["items"]}
    assert "login_blocked" in actions

    # outro usuário no mesmo IP não é afetado (o teto por IP é maior)
    other = f"rl_{uuid.uuid4().hex[:6]}"
    assert client.post("/api/auth/login", json={"username": other, "password": "x"}).status_code == 401

    ratelimit.reset_all()
    ok = client.post("/api/auth/login", json={"username": user, "password": "pw123456"})
    assert ok.status_code == 200


def test_successful_login_clears_failures(monkeypatch):
    monkeypatch.setattr(get_settings(), "LOGIN_MAX_ATTEMPTS", 3)
    user = f"rl_{uuid.uuid4().hex[:6]}"
    client.post("/api/auth/register", json={"username": user, "password": "pw123456"})
    for _ in range(2):
        client.post("/api/auth/login", json={"username": user, "password": "errada"})
    assert client.post("/api/auth/login", json={"username": user, "password": "pw123456"}).status_code == 200
    for _ in range(2):  # contador zerou: mais 2 erros ainda não bloqueiam
        assert client.post("/api/auth/login", json={"username": user, "password": "errada"}).status_code == 401


def test_rate_limit_can_be_disabled(monkeypatch):
    monkeypatch.setattr(get_settings(), "LOGIN_MAX_ATTEMPTS", 0)
    for _ in range(10):
        assert client.post("/api/auth/login", json={"username": "x_off", "password": "e"}).status_code == 401
