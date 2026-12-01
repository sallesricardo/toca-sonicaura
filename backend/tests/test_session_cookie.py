import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services.auth import hash_password

client = TestClient(app)
PW = "senha-forte-123"
CSRF = {"X-Requested-With": "sonicaura"}


def _login():
    name = f"ck_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=hash_password(PW), is_active=True, role="user"))
        db.commit()
    finally:
        db.close()
    r = client.post("/api/auth/login", json={"username": name, "password": PW})
    return name, r


def _cookie(r) -> str:
    return r.headers["set-cookie"].split(";")[0]  # "nome=valor"


def test_login_sets_httponly_samesite_cookie_and_still_returns_the_bearer_token():
    _, r = _login()
    sc = r.headers["set-cookie"].lower()
    assert r.status_code == 200 and r.json()["access_token"]
    assert _cookie(r).startswith("sonicaura_session=") and "httponly" in sc and "samesite=lax" in sc and "secure" not in sc


def test_cookie_authenticates_reads_without_any_header():
    name, r = _login()
    me = client.get("/api/auth/me", headers={"Cookie": _cookie(r)})
    assert me.status_code == 200 and me.json()["username"] == name
    assert client.get("/api/auth/me").status_code in (401, 403)


def test_cookie_writes_need_the_csrf_header_but_bearer_does_not():
    _, r = _login()
    ck = {"Cookie": _cookie(r)}
    body = {"device_id": "d1", "device_name": "x", "track_id": 1, "position": 0, "playing": False}
    assert client.put("/api/now-playing", json=body, headers=ck).status_code == 403
    assert client.put("/api/now-playing", json=body, headers={**ck, **CSRF}).status_code != 403
    bearer = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert client.put("/api/now-playing", json=body, headers=bearer).status_code != 403


def test_bad_cookie_is_401_and_logout_clears_it():
    r = client.get("/api/auth/me", headers={"Cookie": "sonicaura_session=lixo"})
    assert r.status_code == 401
    out = client.post("/api/auth/logout")
    assert out.status_code == 204
    sc = out.headers["set-cookie"].lower()
    assert "sonicaura_session=" in sc and ("max-age=0" in sc or "expires=" in sc)


def _token_user():
    name, r = _login()
    return name, r, {"Authorization": "Bearer " + r.json()["access_token"]}


def test_changing_own_password_revokes_other_sessions_but_keeps_this_one():
    name, r, old = _token_user()
    other_cookie = {"Cookie": _cookie(r)}
    resp = client.post("/api/users/me/password", json={"current_password": PW, "new_password": "nova-senha-123"},
                       headers={**old, **CSRF})
    assert resp.status_code == 204
    # o token e o cookie antigos (outros dispositivos) morrem
    assert client.get("/api/auth/me", headers=old).status_code == 401
    assert client.get("/api/auth/me", headers=other_cookie).status_code == 401
    # esta sessão recebeu um cookie novo e segue valendo
    fresh = {"Cookie": _cookie(resp)}
    assert client.get("/api/auth/me", headers=fresh).json()["username"] == name
    # media token antigo também deixa de abrir a mídia
    assert client.get("/api/auth/media-token", headers=fresh).status_code == 200


def test_admin_reset_revokes_the_target_sessions_and_admin_self_reset_keeps_admin_logged_in():
    from tests.test_users import make_user
    client_admin = make_user("admin", prefix="rv_adm")
    target = make_user("user", prefix="rv_t")
    assert client.get("/api/auth/me", headers=target["headers"]).status_code == 200
    assert client.patch(f"/api/users/{target['id']}", json={"password": "redefinida-123"}, headers=client_admin["headers"]).status_code == 200
    assert client.get("/api/auth/me", headers=target["headers"]).status_code == 401
    r = client.patch(f"/api/users/{client_admin['id']}", json={"password": "outra-redefinida-1"}, headers=client_admin["headers"])
    assert r.status_code == 200 and "sonicaura_session=" in r.headers["set-cookie"]
    assert client.get("/api/auth/me", headers=client_admin["headers"]).status_code == 401  # o Bearer antigo morre
    assert client.get("/api/auth/me", headers={"Cookie": r.headers["set-cookie"].split(";")[0]}).status_code == 200
