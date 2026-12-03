"""Licença em massa: mesma licença/permissão para várias faixas, só catálogo, só admin."""
import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_track_info import _track

client = TestClient(app)


def _license() -> dict:
    tag = uuid.uuid4().hex[:6]
    return client.post("/api/licenses", json={"codigo": f"BL-{tag}", "nome": "Em lote", "url": f"https://example.org/{tag}"}).json()


def _get(track_id: int) -> models.Track:
    db = SessionLocal()
    try:
        t = db.get(models.Track, track_id)
        db.refresh(t)
        db.expunge(t)
        return t
    finally:
        db.close()


def test_bulk_license_applies_to_all_and_reports_missing():
    lic = _license()
    tag = uuid.uuid4().hex[:6]
    a, b = _track(f"/nao/bl-{tag}-a.mp3"), _track(f"/nao/bl-{tag}-b.mp3")
    r = client.post("/api/tracks/bulk-license", json={"ids": [a, b, a, 99999999], "licenca_id": lic["id"], "editavel": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["updated"] == 2 and [f["id"] for f in body["failed"]] == [99999999]
    for tid in (a, b):
        t = _get(tid)
        assert t.licenca_id == lic["id"] and t.editavel is False

    # só "editavel" enviado não mexe na licença; licenca_id null remove
    assert client.post("/api/tracks/bulk-license", json={"ids": [a], "editavel": True}).status_code == 200
    assert _get(a).licenca_id == lic["id"] and _get(a).editavel is True
    assert client.post("/api/tracks/bulk-license", json={"ids": [a, b], "licenca_id": None}).json()["updated"] == 2
    assert _get(b).licenca_id is None


def test_bulk_license_validation():
    tag = uuid.uuid4().hex[:6]
    a = _track(f"/nao/bl-{tag}-v.mp3")
    assert client.post("/api/tracks/bulk-license", json={"ids": [a], "licenca_id": 99999999}).status_code == 422
    assert client.post("/api/tracks/bulk-license", json={"ids": []}).status_code == 422
    assert client.post("/api/tracks/bulk-license", json={"ids": [a], "url_origem": "https://x.org"}).status_code == 422
