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


def test_default_secret_key_rejected_when_protection_on(tmp_path):
    # sem como gravar a chave gerada, o segredo continua o padrão (público)
    stuck = {"SECRET_KEY": DEFAULT_SECRET_KEY, "SECRET_KEY_FILE": "/proc/inexistente/secret_key"}
    validate_settings(Settings(**stuck, AUTH_REQUIRED=False, AUTH_REQUIRED_FOR_CHANGES=False))  # ok: sem proteção
    validate_settings(Settings(SECRET_KEY="uma-chave-longa-e-propria", AUTH_REQUIRED_FOR_CHANGES=True))  # ok
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        validate_settings(Settings(**stuck, AUTH_REQUIRED=True))
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        validate_settings(Settings(**stuck, AUTH_REQUIRED=False, AUTH_REQUIRED_FOR_CHANGES=True))


def test_secret_key_is_generated_once_and_reused(tmp_path):
    f = tmp_path / "sub" / "secret_key"
    first = Settings(SECRET_KEY=DEFAULT_SECRET_KEY, SECRET_KEY_FILE=str(f)).SECRET_KEY
    assert first != DEFAULT_SECRET_KEY and len(first) >= 40 and f.read_text() == first
    assert Settings(SECRET_KEY=DEFAULT_SECRET_KEY, SECRET_KEY_FILE=str(f)).SECRET_KEY == first
    assert Settings(SECRET_KEY="minha", SECRET_KEY_FILE=str(f)).SECRET_KEY == "minha"  # a do .env vence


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


def test_scan_is_limited_to_music_dir(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ALLOW_SCAN_OUTSIDE_MUSIC_DIR", False)
    with tempfile.TemporaryDirectory() as outside:
        r = client.post("/api/scan", json={"music_dir": outside})
        assert r.status_code == 403
    # caminho que "escapa" com .. também é recusado
    r = client.post("/api/scan", json={"music_dir": os.path.join(s.MUSIC_DIR, "..")})
    assert r.status_code == 403
    # a própria pasta e subpastas passam
    sub = os.path.join(s.MUSIC_DIR, "sub")
    os.makedirs(sub, exist_ok=True)
    from tests.test_trash import scan
    assert scan(sub)["state"] == "completed"
    assert scan(s.MUSIC_DIR)["state"] == "completed"


def test_scan_blocks_symlink_escape(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ALLOW_SCAN_OUTSIDE_MUSIC_DIR", False)
    with tempfile.TemporaryDirectory() as outside:
        link = os.path.join(s.MUSIC_DIR, "atalho")
        os.symlink(outside, link)
        try:
            assert client.post("/api/scan", json={"music_dir": link}).status_code == 403
        finally:
            os.unlink(link)


def _req(peer, xff=None):
    from starlette.requests import Request

    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_client_ip_uses_forwarded_header_only_from_trusted_proxy(monkeypatch):
    from app.api.deps import client_ip

    s = get_settings()
    monkeypatch.setattr(s, "TRUSTED_PROXIES", "")
    assert client_ip(_req("10.0.0.5", "1.2.3.4")) == "10.0.0.5"  # sem proxies confiáveis: ignora o header

    monkeypatch.setattr(s, "TRUSTED_PROXIES", "10.0.0.0/8, 172.18.0.2")
    assert client_ip(_req("10.0.0.5", "203.0.113.9")) == "203.0.113.9"
    assert client_ip(_req("172.18.0.2", "203.0.113.9, 10.1.1.1")) == "203.0.113.9"  # cadeia de proxies
    # cliente forjando o próprio IP: vale o último hop não confiável, não o primeiro da lista
    assert client_ip(_req("10.0.0.5", "6.6.6.6, 203.0.113.9")) == "203.0.113.9"
    assert client_ip(_req("192.168.1.9", "6.6.6.6")) == "192.168.1.9"  # par não é proxy: ignora
    assert client_ip(_req("10.0.0.5")) == "10.0.0.5"  # sem header
