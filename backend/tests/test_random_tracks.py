"""POST /api/tracks/random: sorteio para o modo aleatório (mesmos filtros da lista, sem repetir o que já está na fila)."""
import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_track_info import _track

client = TestClient(app)


def _set_genre(ids, genero):
    db = SessionLocal()
    try:
        for t in db.query(models.Track).filter(models.Track.id.in_(ids)).all():
            t.genero = genero
        db.commit()
    finally:
        db.close()


def test_random_respects_filters_exclude_and_count():
    tag = uuid.uuid4().hex[:8]
    ids = [_track(f"/nao/rd-{tag}-{i}.mp3") for i in range(6)]
    _set_genre(ids, f"G-{tag}")

    r = client.post("/api/tracks/random", json={"count": 4, "genero": f"G-{tag}"})
    assert r.status_code == 200, r.text
    got = [t["id"] for t in r.json()]
    assert len(got) == 4 and len(set(got)) == 4 and set(got) <= set(ids)

    # excluindo parte do conjunto, só voltam as restantes (e nunca mais do que existe)
    rest = client.post("/api/tracks/random", json={"count": 50, "genero": f"G-{tag}", "exclude": ids[:4]}).json()
    assert sorted(t["id"] for t in rest) == sorted(ids[4:])
    assert client.post("/api/tracks/random", json={"count": 5, "genero": f"G-{tag}", "exclude": ids}).json() == []
    assert client.post("/api/tracks/random", json={"genero": "não-existe-" + tag}).json() == []


def test_random_skips_trashed_and_missing_and_varies():
    tag = uuid.uuid4().hex[:8]
    ids = [_track(f"/nao/rv-{tag}-{i}.mp3") for i in range(12)]
    _set_genre(ids, f"V-{tag}")
    db = SessionLocal()
    try:
        db.get(models.Track, ids[0]).is_deleted = True
        db.get(models.Track, ids[1]).is_missing = True
        db.commit()
    finally:
        db.close()
    orders = set()
    for _ in range(8):
        got = [t["id"] for t in client.post("/api/tracks/random", json={"count": 10, "genero": f"V-{tag}"}).json()]
        assert len(got) == 10 and ids[0] not in got and ids[1] not in got
        orders.add(tuple(got))
    assert len(orders) > 1  # não devolve sempre a mesma ordem


def test_random_validation():
    assert client.post("/api/tracks/random", json={"count": 0}).status_code == 422
    assert client.post("/api/tracks/random", json={"count": 201}).status_code == 422
    assert client.post("/api/tracks/random", json={"exclude": list(range(1501))}).status_code == 422
    assert client.post("/api/tracks/random", json={"sql": "x"}).status_code == 422
