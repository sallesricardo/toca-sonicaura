"""Com login obrigatório (AUTH_REQUIRED) nada funciona sem entrar, exceto health/login/cadastro."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services.auth import create_access_token, create_media_token, hash_password

client = TestClient(app)
PW = "senha-forte-123"


@pytest.fixture(autouse=True)
def login_required(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED", True)


def _user(role="user", active=True):
    name = f"lr_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=hash_password(PW), is_active=active, role=role))
        db.commit()
    finally:
        db.close()
    return name


def _login(name):
    return {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": name, "password": PW}).json()["access_token"]}


ROUTES = [
    ("GET", "/api/tracks"), ("GET", "/api/tracks/1"), ("GET", "/api/tracks/1/info"), ("GET", "/api/stream/1"), ("GET", "/api/albums/1/cover"),
    ("GET", "/api/artists"), ("GET", "/api/albums"), ("GET", "/api/stats"), ("GET", "/api/suggestions?q=a"),
    ("GET", "/api/scan/status"), ("POST", "/api/scan"), ("GET", "/api/duplicates"), ("GET", "/api/trash"),
    ("POST", "/api/organize"), ("GET", "/api/audit"), ("PUT", "/api/albums/1/cover"), ("DELETE", "/api/albums/1/cover"), ("GET", "/api/audit/summary"), ("GET", "/api/audit/export"), ("POST", "/api/audit/purge"), ("GET", "/api/playlists"), ("POST", "/api/playlists"),
    ("GET", "/api/now-playing"), ("PUT", "/api/now-playing"), ("GET", "/api/favorites/ids"), ("PUT", "/api/favorites/1"), ("GET", "/api/users"), ("GET", "/api/licenses"), ("POST", "/api/licenses"), ("PATCH", "/api/tracks/1/license"), ("POST", "/api/tracks/bulk-license"), ("GET", "/api/admin/stats"), ("POST", "/api/users/me/password"), ("GET", "/api/auth/me"),
    ("GET", "/api/auth/media-token"), ("DELETE", "/api/tracks/1"),
    ("GET", "/api/podcasts"), ("POST", "/api/podcasts"), ("GET", "/api/podcasts/1/cover"), ("GET", "/api/podcasts/1/episodes"), ("POST", "/api/podcasts/episodes/1/download"),
]


@pytest.mark.parametrize("method,path", ROUTES)
def test_everything_needs_login(method, path):
    r = client.request(method, path)
    assert r.status_code == 401, (method, path, r.status_code)


def test_health_login_and_register_stay_open():
    h = client.get("/api/health").json()
    assert h["auth_required"] is True and h["login_required"] is True
    assert client.post("/api/auth/login", json={"username": "x", "password": "y"}).status_code == 401  # recusa, não "exige login"
    assert client.post("/api/auth/register", json={"username": "", "password": "y"}).status_code != 401


def test_logged_in_user_can_use_the_app():
    h = _login(_user())
    assert client.get("/api/tracks", headers=h).status_code == 200
    assert client.get("/api/playlists", headers=h).status_code == 200
    assert client.get("/api/stats", headers=h).status_code == 200


def test_registration_closed_once_there_are_users():
    _user()  # garante que já existe conta
    r = client.post("/api/auth/register", json={"username": f"x_{uuid.uuid4().hex[:6]}", "password": PW})
    assert r.status_code == 403
    assert client.get("/api/health").json()["registration_open"] is False


def test_first_account_can_register_when_there_are_no_users():
    db = SessionLocal()
    try:
        db.query(models.User).delete()
        db.commit()
    finally:
        db.close()
    assert client.get("/api/health").json()["registration_open"] is True
    r = client.post("/api/auth/register", json={"username": "primeira", "password": PW})
    assert r.status_code == 201 and r.json()["role"] == "admin"
    assert client.post("/api/auth/register", json={"username": "segunda", "password": PW}).status_code == 403


def test_media_token_opens_only_audio_and_covers_via_query():
    name = _user()
    h = _login(name)
    r = client.get("/api/auth/media-token", headers=h)
    assert r.status_code == 200
    media = r.json()["token"]
    # áudio e capa: passam da autenticação (404 = faixa/álbum inexistente, não 401)
    assert client.get(f"/api/stream/99999999?token={media}").status_code == 404
    assert client.get(f"/api/albums/99999999/cover?token={media}").status_code == 404
    # nenhuma outra rota aceita o token na URL...
    assert client.get(f"/api/tracks?token={media}").status_code == 401
    assert client.get(f"/api/users?token={media}").status_code == 401
    # ... nem no cabeçalho
    assert client.get("/api/tracks", headers={"Authorization": f"Bearer {media}"}).status_code == 401
    # e o token normal na URL não vale (evita vazar a credencial completa em logs)
    access = h["Authorization"].split()[1]
    assert client.get(f"/api/stream/1?token={access}").status_code == 401
    assert client.get("/api/stream/1?token=lixo").status_code == 401
    # só leitura (GET): nem uma rota de escrita aceita
    assert client.put(f"/api/now-playing?token={media}", json={"device_id": "x" * 8}).status_code == 401


def test_media_token_stops_working_when_account_is_deactivated_or_deleted():
    name = _user()
    media = create_media_token(name)
    assert client.get(f"/api/stream/99999999?token={media}").status_code == 404
    db = SessionLocal()
    try:
        db.query(models.User).filter(models.User.username == name).update({"is_active": False})
        db.commit()
    finally:
        db.close()
    assert client.get(f"/api/stream/99999999?token={media}").status_code == 401
    assert client.get(f"/api/stream/1?token={create_media_token('fantasma')}").status_code == 401


def test_expired_media_token_is_rejected():
    from datetime import timedelta

    name = _user()
    old = create_access_token({"sub": name, "scope": "media"}, expires_delta=timedelta(seconds=-5))
    assert client.get(f"/api/stream/1?token={old}").status_code == 401


def test_deactivated_user_cannot_use_existing_session():
    name = _user()
    h = _login(name)
    db = SessionLocal()
    try:
        db.query(models.User).filter(models.User.username == name).update({"is_active": False})
        db.commit()
    finally:
        db.close()
    assert client.get("/api/tracks", headers=h).status_code == 403
