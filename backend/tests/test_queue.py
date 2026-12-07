"""Fila de reprodução no servidor: uma por usuário, a última gravação vence."""
from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_users import make_user

client = TestClient(app)


def test_queue_needs_login():
    assert client.get("/api/queue").status_code == 401
    assert client.put("/api/queue", json={"ids": []}).status_code == 401


def test_empty_by_default_then_roundtrip_and_overwrite():
    h = make_user()["headers"]
    assert client.get("/api/queue", headers=h).json() == {"ids": [], "index": -1, "position": 0.0, "shuffle": False, "repeat": "off", "source": None}
    body = {"ids": [5, 3, 9], "index": 1, "position": 42.5, "shuffle": True, "repeat": "all", "source": {"genero": "Rock", "favoritas": True}}
    assert client.put("/api/queue", headers=h, json=body).status_code == 200
    got = client.get("/api/queue", headers=h).json()
    assert got["source"].items() >= body["source"].items()  # os demais filtros voltam como null
    assert {**got, "source": None} == {**body, "source": None}
    # a última gravação vence
    assert client.put("/api/queue", headers=h, json={"ids": [7], "index": 0}).status_code == 200
    got = client.get("/api/queue", headers=h).json()
    assert got["ids"] == [7] and got["index"] == 0 and got["position"] == 0 and got["repeat"] == "off"


def test_each_user_has_their_own_queue():
    one, two = make_user(), make_user()
    client.put("/api/queue", headers=one["headers"], json={"ids": [1, 2], "index": 0})
    assert client.get("/api/queue", headers=one["headers"]).json()["ids"] == [1, 2]
    assert client.get("/api/queue", headers=two["headers"]).json()["ids"] == []


def test_index_out_of_range_is_dropped_and_input_is_validated():
    h = make_user()["headers"]
    r = client.put("/api/queue", headers=h, json={"ids": [1, 2], "index": 5})
    assert r.status_code == 200 and r.json()["index"] == -1
    for bad in ({"ids": list(range(1001))}, {"ids": [1], "repeat": "x"}, {"ids": [1], "position": -1}, {"ids": [1], "index": -2}, {"ids": [1], "extra": 1}):
        assert client.put("/api/queue", headers=h, json=bad).status_code == 422


def test_queue_is_removed_with_the_user():
    admin, victim = make_user(role="admin"), make_user()
    client.put("/api/queue", headers=victim["headers"], json={"ids": [1], "index": 0})
    assert client.delete(f"/api/users/{victim['id']}", headers=admin["headers"]).status_code == 204
    db = SessionLocal()
    try:
        assert db.get(models.UserQueue, victim["id"]) is None
    finally:
        db.close()


def test_source_roundtrip_and_validation():
    h = make_user()["headers"]
    src = {"q": "halo", "artista_id": 3, "favoritas": False}
    client.put("/api/queue", headers=h, json={"ids": [1], "index": 0, "shuffle": True, "source": src})
    assert client.get("/api/queue", headers=h).json()["source"].items() >= src.items()
    client.put("/api/queue", headers=h, json={"ids": [1], "index": 0})  # sem origem: limpa
    assert client.get("/api/queue", headers=h).json()["source"] is None
    assert client.put("/api/queue", headers=h, json={"ids": [1], "source": {"sql": "x"}}).status_code == 422


def test_ordered_source_fields():
    h = make_user()["headers"]
    src = {"genero": "Rock", "sort": "titulo", "order": "desc", "offset": 31}
    client.put("/api/queue", headers=h, json={"ids": [1], "index": 0, "source": src})
    assert client.get("/api/queue", headers=h).json()["source"].items() >= src.items()
    for bad in ({"sort": "drop table"}, {"order": "sideways"}, {"offset": -1}):
        assert client.put("/api/queue", headers=h, json={"ids": [1], "source": bad}).status_code == 422
