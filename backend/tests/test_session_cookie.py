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
