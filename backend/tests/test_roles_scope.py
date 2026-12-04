"""Usuário comum: não mexe em lixeira/organizar/duplicatas, só vê a própria atividade e troca a própria senha."""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services import audit
from tests.test_login_required import PW, _login, _user

client = TestClient(app)


@pytest.fixture(autouse=True)
def login_required(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED", True)


LIBRARY_ROUTES = [
    ("GET", "/api/trash"), ("POST", "/api/trash/1/restore"), ("DELETE", "/api/trash/1"),
    ("POST", "/api/organize"), ("GET", "/api/duplicates"), ("POST", "/api/duplicates/detect"),
    ("POST", "/api/duplicates/1/resolve"), ("POST", "/api/scan"), ("GET", "/api/musicbrainz/tracks/1"), ("GET", "/api/musicbrainz/tracks/1/acoustid"), ("POST", "/api/musicbrainz/tracks/1/cover"), ("POST", "/api/scan/licenses"), ("DELETE", "/api/tracks/1/lyrics"), ("PATCH", "/api/tracks/1/license"), ("POST", "/api/tracks/bulk-license"), ("GET", "/api/admin/stats"),
]


@pytest.mark.parametrize("method,path", LIBRARY_ROUTES)
def test_library_management_is_admin_only(method, path):
    plain = _login(_user("user"))
    assert client.request(method, path, headers=plain, json={}).status_code == 403
    admin = _login(_user("admin"))
    assert client.request(method, path, headers=admin, json={}).status_code != 403


def test_common_user_sees_only_own_activity_admin_sees_all():
    a, b = _user("user"), _user("user")
    audit.record(None, "track_played", username=a, target="faixa de A")
    audit.record(None, "track_played", username=b, target="faixa de B")
    items = client.get("/api/audit?limit=200", headers=_login(a)).json()["items"]
    assert items and {i["username"] for i in items} == {a}
    # buscar pelo nome de outro usuário não vaza nada
    assert client.get(f"/api/audit?q={b}", headers=_login(a)).json()["total"] == 0
    seen = {i["username"] for i in client.get("/api/audit?limit=200", headers=_login(_user("admin"))).json()["items"]}
    assert {a, b} <= seen


def test_own_password_change():
    name = _user("user")
    h = _login(name)
    url = "/api/users/me/password"
    assert client.post(url, json={"current_password": "errada", "new_password": "nova-senha-123"}, headers=h).status_code == 400
    assert client.post(url, json={"current_password": PW, "new_password": "curta"}, headers=h).status_code == 422
    assert client.post(url, json={"current_password": PW, "new_password": "nova-senha-123"}, headers=h).status_code == 204
    assert client.post("/api/auth/login", json={"username": name, "password": PW}).status_code == 401
    assert client.post("/api/auth/login", json={"username": name, "password": "nova-senha-123"}).status_code == 200
    assert client.post(url, json={"current_password": PW, "new_password": "nova-senha-123"}).status_code == 401


def test_common_user_cannot_use_the_admin_users_api():
    h = _login(_user("user"))
    assert client.get("/api/users", headers=h).status_code == 403
