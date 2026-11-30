import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from tests.test_duplicates import write_wav
from tests.test_trash import scan

client = TestClient(app)


def actions(**params) -> list:
    r = client.get("/api/audit", params={"limit": 200, **params})
    assert r.status_code == 200
    return r.json()["items"]


def test_login_and_register_are_audited():
    user = f"aud_{uuid.uuid4().hex[:8]}"
    assert client.post("/api/auth/register", json={"username": user, "password": "pw123456"}).status_code == 201
    client.post("/api/auth/login", json={"username": user, "password": "errada"})
    client.post("/api/auth/login", json={"username": user, "password": "pw123456"})

    by_action = {i["action"] for i in actions(q=user)}
    assert {"register", "login_failed", "login_success"} <= by_action
    assert all(i["username"] == user for i in actions(q=user))
    failed = actions(action="login_failed", q=user)
    assert len(failed) == 1 and failed[0]["ip"]


def test_audit_never_stores_passwords():
    user = f"aud_{uuid.uuid4().hex[:8]}"
    client.post("/api/auth/login", json={"username": user, "password": "SenhaSecreta!"})
    assert "SenhaSecreta" not in client.get("/api/audit", params={"q": user}).text


@pytest.mark.usefixtures("clean_db")
def test_admin_actions_are_audited():
    with tempfile.TemporaryDirectory() as d:
        write_wav(f"{d}/A/B/01.wav", 100)
        scan(d)
        tid = client.get("/api/tracks").json()[0]["id"]
        assert client.patch(f"/api/tracks/{tid}/metadata", json={"genero": "Rock"}).status_code == 200
        item = client.delete(f"/api/tracks/{tid}").json()
        assert client.post(f"/api/trash/{item['id']}/restore").status_code == 200
        client.delete(f"/api/tracks/{tid}")
        pending = client.get("/api/trash").json()[0]
        assert client.delete(f"/api/trash/{pending['id']}").status_code == 204

    got = {i["action"] for i in actions()}
    assert {"scan_started", "scan_finished", "metadata_updated", "track_trashed",
            "track_restored", "trash_purged"} <= got
    meta = actions(action="metadata_updated")[0]
    assert meta["detail"] == {"campos": ["genero"]}


def test_audit_pagination_and_order():
    for _ in range(3):
        client.post("/api/auth/login", json={"username": "pagina", "password": "x"})
    page = client.get("/api/audit", params={"action": "login_failed", "limit": 2}).json()
    assert len(page["items"]) == 2 and page["total"] >= 3
    ids = [i["id"] for i in page["items"]]
    assert ids == sorted(ids, reverse=True)
    assert client.get("/api/audit", params={"limit": 0}).status_code == 422


def test_protected_mode(monkeypatch):
    client.post("/api/auth/register", json={"username": f"base_{uuid.uuid4().hex[:6]}", "password": "pw123456"})  # garante que há conta
    s = get_settings()
    monkeypatch.setattr(s, "AUTH_REQUIRED_FOR_CHANGES", True)
    health = client.get("/api/health").json()
    assert health["auth_required"] is True
    # já existem usuários (testes anteriores) -> cadastro fechado
    assert health["registration_open"] is False
    r = client.post("/api/auth/register", json={"username": "novo_x", "password": "pw123456"})
    assert r.status_code == 403
    assert client.get("/api/audit").status_code == 401
    assert client.post("/api/scan").status_code == 401
    assert client.delete("/api/tracks/1").status_code == 401
    # leitura continua aberta
    assert client.get("/api/tracks").status_code == 200

    monkeypatch.setattr(s, "AUTH_REQUIRED_FOR_CHANGES", False)
    token = None
    user = f"prot_{uuid.uuid4().hex[:6]}"
    client.post("/api/auth/register", json={"username": user, "password": "pw123456"})
    token = client.post("/api/auth/login", json={"username": user, "password": "pw123456"}).json()["access_token"]
    monkeypatch.setattr(s, "AUTH_REQUIRED_FOR_CHANGES", True)
    ok = client.get("/api/audit", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200
    bad = client.get("/api/audit", headers={"Authorization": "Bearer lixo"})
    assert bad.status_code == 401


def test_registration_flag_override(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ALLOW_REGISTRATION", False)
    assert client.post("/api/auth/register", json={"username": "zzz_x", "password": "pw123456"}).status_code == 403
