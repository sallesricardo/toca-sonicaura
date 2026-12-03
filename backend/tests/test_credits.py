"""Página de créditos (TASL): só faixas com licença, sem lixeira, na ordem artista/título."""
import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_track_info import _track

client = TestClient(app)


def test_credits_lists_only_licensed_visible_tracks_with_tasl_fields():
    tag = uuid.uuid4().hex[:6]
    lic = client.post("/api/licenses", json={
        "codigo": f"CC-{tag}", "nome": "BY teste", "url": "https://creativecommons.org/licenses/by/4.0/",
        "texto_exibicao": "Atribuição 4.0 Internacional",
    }).json()
    licensed, plain, trashed = _track(f"/nao/cred-{tag}-a.mp3"), _track(f"/nao/cred-{tag}-b.mp3"), _track(f"/nao/cred-{tag}-c.mp3")
    db = SessionLocal()
    try:
        for tid, license_id, deleted in ((licensed, lic["id"], False), (trashed, lic["id"], True)):
            t = db.get(models.Track, tid)
            t.licenca_id, t.is_deleted = license_id, deleted
        db.get(models.Track, licensed).url_origem = "https://fonte.example/faixa"
        db.commit()
    finally:
        db.close()

    body = client.get("/api/credits").json()
    ids = [i["track_id"] for i in body["itens"]]
    assert licensed in ids and plain not in ids and trashed not in ids
    assert body["total"] == len(body["itens"])
    item = next(i for i in body["itens"] if i["track_id"] == licensed)
    assert item["titulo"] == "Informada" and item["autor"] == "Banda Info" and item["album"] == "Disco Info"
    assert item["fonte"] == "https://fonte.example/faixa"
    assert item["licenca"] == {
        "codigo": f"CC-{tag}", "nome": "BY teste", "url": "https://creativecommons.org/licenses/by/4.0/",
        "texto_exibicao": "Atribuição 4.0 Internacional",
    }
