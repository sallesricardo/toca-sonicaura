import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from tests.test_playlists import _track
from tests.test_login_required import _login, _user

client = TestClient(app)


def _code() -> str:
    return f"T-{uuid.uuid4().hex[:8]}"


def _new_license(**extra) -> dict:
    body = {"codigo": _code(), "nome": "Licença de teste", "url": "https://creativecommons.org/licenses/by/4.0/",
            "texto_exibicao": "Licenciada sob teste", **extra}
    r = client.post("/api/licenses", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_license_crud_and_uniqueness():
    lic = _new_license()
    assert lic["em_uso"] == 0
    assert client.post("/api/licenses", json={"codigo": lic["codigo"].lower(), "nome": "x"}).status_code == 409
    r = client.patch(f"/api/licenses/{lic['id']}", json={"nome": "Novo nome", "texto_exibicao": ""})
    assert r.json()["nome"] == "Novo nome" and r.json()["texto_exibicao"] is None
    assert lic["codigo"] in [l["codigo"] for l in client.get("/api/licenses").json()]
    assert client.delete(f"/api/licenses/{lic['id']}").status_code == 204
    assert client.delete(f"/api/licenses/{lic['id']}").status_code == 404


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "ftp://x.org/a", "creativecommons.org", "data:text/html,x"])
def test_links_must_be_http(bad):
    assert client.post("/api/licenses", json={"codigo": _code(), "nome": "x", "url": bad}).status_code == 422
    tid = _track("Qualquer")
    assert client.patch(f"/api/tracks/{tid}/license", json={"url_origem": bad}).status_code == 422


def test_track_license_fields_and_license_in_use_cannot_be_deleted():
    lic = _new_license()
    tid = _track("Com licença")
    r = client.patch(f"/api/tracks/{tid}/license", json={"licenca_id": lic["id"], "url_origem": "https://fma.example/faixa", "editavel": False})
    assert r.status_code == 200
    body = r.json()
    assert body["editavel"] is False and body["licenca_codigo"] == lic["codigo"] and body["url_origem"] == "https://fma.example/faixa"
    assert next(l for l in client.get("/api/licenses").json() if l["id"] == lic["id"])["em_uso"] == 1
    assert client.delete(f"/api/licenses/{lic['id']}").status_code == 409
    info = client.get(f"/api/tracks/{tid}/info").json()["licenca"]
    assert info["codigo"] == lic["codigo"] and info["texto_exibicao"] == "Licenciada sob teste" and info["editavel"] is False
    # remover a licença e voltar a ser editável
    r = client.patch(f"/api/tracks/{tid}/license", json={"licenca_id": None, "editavel": True, "url_origem": None})
    assert r.json()["licenca_codigo"] is None and r.json()["editavel"] is True and r.json()["url_origem"] is None
    assert client.delete(f"/api/licenses/{lic['id']}").status_code == 204
    assert client.patch(f"/api/tracks/{tid}/license", json={"licenca_id": 999999}).status_code == 422
    assert client.patch(f"/api/tracks/{tid}/license", json={}).status_code == 400


def test_non_editable_track_refuses_metadata_edits_single_and_bulk():
    tid, other = _track("Protegida"), _track("Livre")
    client.patch(f"/api/tracks/{tid}/license", json={"editavel": False})
    r = client.patch(f"/api/tracks/{tid}/metadata", json={"genero": "Rock"})
    assert r.status_code == 403 and "não editável" in r.json()["detail"]
    bulk = client.post("/api/tracks/bulk-metadata", json={"ids": [tid], "genero": "Rock"}).json()
    assert bulk["updated"] == 0 and "não editável" in bulk["failed"][0]["error"]
    # a faixa livre não é afetada pela regra (aqui falha só porque o arquivo de teste não existe)
    assert client.patch(f"/api/tracks/{other}/metadata", json={"genero": "Rock"}).status_code != 403


def test_only_admin_manages_licenses_when_protected(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED", True)
    plain, admin = _login(_user("user")), _login(_user("admin"))
    code = _code()
    assert client.post("/api/licenses", json={"codigo": code, "nome": "x"}, headers=plain).status_code == 403
    assert client.get("/api/licenses", headers=plain).status_code == 200  # qualquer logado lê
    lid = client.post("/api/licenses", json={"codigo": code, "nome": "x"}, headers=admin).json()["id"]
    assert client.patch(f"/api/licenses/{lid}", json={"nome": "y"}, headers=plain).status_code == 403
    assert client.delete(f"/api/licenses/{lid}", headers=plain).status_code == 403
    tid = _track("Pela admin")
    assert client.patch(f"/api/tracks/{tid}/license", json={"editavel": False}, headers=plain).status_code == 403
    assert client.patch(f"/api/tracks/{tid}/license", json={"editavel": False}, headers=admin).status_code == 200
