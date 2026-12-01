import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services.auth import hash_password

client = TestClient(app)
PW = "senha-forte-123"


def make_user(role="user", active=True, prefix="u") -> dict:
    """Cria direto no banco e devolve {id, username, headers}."""
    name = f"{prefix}_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=hash_password(PW), is_active=active, role=role)
        db.add(u)
        db.commit()
        uid = u.id
    finally:
        db.close()
    token = client.post("/api/auth/login", json={"username": name, "password": PW}).json().get("access_token")
    return {"id": uid, "username": name, "headers": {"Authorization": f"Bearer {token}"} if token else {}}


@pytest.fixture
def admin():
    """Um admin ativo; os demais admins do banco são rebaixados para o teste ser determinístico."""
    db = SessionLocal()
    try:
        db.query(models.User).filter(models.User.role == "admin").update({"role": "user"})
        db.commit()
    finally:
        db.close()
    return make_user("admin", prefix="adm")


def test_only_admin_can_use_the_users_api():
    plain = make_user("user")
    assert client.get("/api/users").status_code == 401
    assert client.get("/api/users", headers=plain["headers"]).status_code == 403
    assert client.post("/api/users", json={"username": "x", "password": PW}, headers=plain["headers"]).status_code == 403
    assert client.patch(f"/api/users/{plain['id']}", json={"role": "admin"}, headers=plain["headers"]).status_code == 403
    assert client.delete(f"/api/users/{plain['id']}", headers=plain["headers"]).status_code == 403


def test_me_exposes_the_role(admin):
    assert client.get("/api/auth/me", headers=admin["headers"]).json()["role"] == "admin"


def test_list_and_create_user_and_login_works(admin):
    name = f"novo_{uuid.uuid4().hex[:6]}"
    r = client.post("/api/users", json={"username": f" {name} ", "password": PW, "role": "user"}, headers=admin["headers"])
    assert r.status_code == 201 and r.json()["username"] == name and r.json()["role"] == "user"
    assert "password" not in r.text and "hashed" not in r.text
    assert name in [u["username"] for u in client.get("/api/users", headers=admin["headers"]).json()]
    assert client.post("/api/auth/login", json={"username": name, "password": PW}).status_code == 200


def test_create_validation(admin):
    h = admin["headers"]
    assert client.post("/api/users", json={"username": "a", "password": "curta"}, headers=h).status_code == 422
    assert client.post("/api/users", json={"username": "   ", "password": PW}, headers=h).status_code == 422
    assert client.post("/api/users", json={"username": "z", "password": PW, "role": "root"}, headers=h).status_code == 422
    dup = client.post("/api/users", json={"username": admin["username"].upper(), "password": PW}, headers=h)
    assert dup.status_code == 409  # sem diferenciar maiúsculas


def test_change_role_deactivate_and_reactivate(admin):
    other = make_user("user")
    h = admin["headers"]
    assert client.patch(f"/api/users/{other['id']}", json={"role": "admin"}, headers=h).json()["role"] == "admin"
    assert client.get("/api/users", headers=other["headers"]).status_code == 200  # agora pode
    # desativar: o token que já existia para de funcionar na hora, e o login também
    assert client.patch(f"/api/users/{other['id']}", json={"is_active": False}, headers=h).json()["is_active"] is False
    assert client.get("/api/users", headers=other["headers"]).status_code == 403
    assert client.post("/api/auth/login", json={"username": other["username"], "password": PW}).status_code == 403
    client.patch(f"/api/users/{other['id']}", json={"is_active": True}, headers=h)
    assert client.post("/api/auth/login", json={"username": other["username"], "password": PW}).status_code == 200
    assert client.patch(f"/api/users/{other['id']}", json={"role": "chefe"}, headers=h).status_code == 422


def test_password_reset_and_not_logged(admin):
    other = make_user("user")
    new = "outra-senha-456"
    assert client.patch(f"/api/users/{other['id']}", json={"password": "curta"}, headers=admin["headers"]).status_code == 422
    assert client.patch(f"/api/users/{other['id']}", json={"password": new}, headers=admin["headers"]).status_code == 200
    assert client.post("/api/auth/login", json={"username": other["username"], "password": PW}).status_code == 401
    assert client.post("/api/auth/login", json={"username": other["username"], "password": new}).status_code == 200
    audit = client.get("/api/audit", params={"q": other["username"], "limit": 50}).text
    assert new not in audit and PW not in audit and "senha_redefinida" in audit


def test_cannot_remove_the_last_active_admin(admin):
    h, me = admin["headers"], admin["id"]
    msg = "pelo menos um administrador"
    assert msg in client.patch(f"/api/users/{me}", json={"role": "user"}, headers=h).json()["detail"]
    assert client.patch(f"/api/users/{me}", json={"is_active": False}, headers=h).status_code == 400  # a própria conta
    assert client.delete(f"/api/users/{me}", headers=h).status_code == 400
    # com um segundo admin, rebaixar-se é permitido; e o outro vira o último
    second = make_user("admin")
    assert client.patch(f"/api/users/{me}", json={"role": "user"}, headers=h).status_code == 200
    r = client.patch(f"/api/users/{second['id']}", json={"role": "user"}, headers=second["headers"])
    assert r.status_code == 409 and msg in r.json()["detail"]
    third = make_user("admin")
    # desativar/excluir o outro admin também respeita a regra: ainda sobra o terceiro
    assert client.patch(f"/api/users/{second['id']}", json={"is_active": False}, headers=third["headers"]).status_code == 200
    assert client.delete(f"/api/users/{second['id']}", headers=third["headers"]).status_code == 204


def test_last_admin_cannot_be_deactivated_by_another_admin_who_is_inactive_or_missing(admin):
    # o único admin ativo é `admin`; um admin inativo não conta como alternativa
    ghost = make_user("admin", active=False)
    r = client.patch(f"/api/users/{admin['id']}", json={"role": "user"}, headers=admin["headers"])
    assert r.status_code == 409
    assert client.delete(f"/api/users/{ghost['id']}", headers=admin["headers"]).status_code == 204  # inativo pode sair


def test_delete_user_and_unknown_id(admin):
    other = make_user("user")
    assert client.delete(f"/api/users/{other['id']}", headers=admin["headers"]).status_code == 204
    assert client.delete(f"/api/users/{other['id']}", headers=admin["headers"]).status_code == 404
    assert client.get("/api/auth/me", headers=other["headers"]).status_code == 401  # token de conta apagada
    assert client.patch("/api/users/99999999", json={"role": "user"}, headers=admin["headers"]).status_code == 404


def test_actions_are_audited(admin):
    name = f"aud_{uuid.uuid4().hex[:6]}"
    uid = client.post("/api/users", json={"username": name, "password": PW}, headers=admin["headers"]).json()["id"]
    client.patch(f"/api/users/{uid}", json={"role": "admin"}, headers=admin["headers"])
    client.delete(f"/api/users/{uid}", headers=admin["headers"])
    items = client.get("/api/audit", params={"q": name, "limit": 50}).json()["items"]
    assert {"user_created", "user_updated", "user_deleted"} <= {i["action"] for i in items}
    assert all(i["username"] == admin["username"] for i in items if i["action"].startswith("user_"))


def test_first_registered_account_becomes_admin_then_users(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "ALLOW_REGISTRATION", True)
    db = SessionLocal()
    try:
        db.query(models.User).update({"role": "user"})
        db.commit()
    finally:
        db.close()
    a = client.post("/api/auth/register", json={"username": f"p1_{uuid.uuid4().hex[:6]}", "password": PW}).json()
    b = client.post("/api/auth/register", json={"username": f"p2_{uuid.uuid4().hex[:6]}", "password": PW}).json()
    assert a["role"] == "admin" and b["role"] == "user"


def test_ensure_admin_promotes_oldest_active_when_none():
    from app.services.permissions import active_admins, ensure_admin

    db = SessionLocal()
    try:
        db.query(models.User).update({"role": "user"})
        db.commit()
        promoted = ensure_admin(db)
        assert promoted and active_admins(db) == 1
        assert ensure_admin(db) is None
    finally:
        db.close()


def test_list_shows_last_known_activity(admin):
    from app.services import audit

    quiet = make_user("user", prefix="quieto")
    # make_user faz login => já há uma atividade; um usuário sem nenhuma entrada vem como None
    db = SessionLocal()
    try:
        db.query(models.AuditLog).filter(models.AuditLog.username == quiet["username"]).delete()
        db.commit()
    finally:
        db.close()
    audit.record(None, "track_played", username=admin["username"], target="x")
    rows = {u["username"]: u for u in client.get("/api/users", headers=admin["headers"]).json()}
    assert rows[quiet["username"]]["last_activity"] is None
    assert rows[admin["username"]]["last_activity"]
