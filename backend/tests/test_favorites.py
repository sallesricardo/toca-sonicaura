import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_playlists import _set_deleted, _track
from tests.test_users import make_user

client = TestClient(app)


def _ids(headers):
    r = client.get("/api/favorites/ids", headers=headers)
    assert r.status_code == 200
    return r.json()


def test_favorites_need_login():
    assert client.get("/api/favorites/ids").status_code == 401
    assert client.put("/api/favorites/1").status_code == 401
    assert client.delete("/api/favorites/1").status_code == 401
    assert client.get("/api/tracks", params={"favoritas": True}).status_code == 401


def test_add_remove_are_idempotent_and_ordered_newest_first():
    me = make_user()
    h = me["headers"]
    a, b = _track(f"A-{uuid.uuid4().hex[:6]}"), _track(f"B-{uuid.uuid4().hex[:6]}")
    assert client.put(f"/api/favorites/{a}", headers=h).status_code == 204
    assert client.put(f"/api/favorites/{a}", headers=h).status_code == 204  # repetir não duplica
    assert client.put(f"/api/favorites/{b}", headers=h).status_code == 204
    assert _ids(h) == [b, a]
    assert client.delete(f"/api/favorites/{a}", headers=h).status_code == 204
    assert client.delete(f"/api/favorites/{a}", headers=h).status_code == 204  # idem
    assert _ids(h) == [b]
    assert client.put("/api/favorites/99999999", headers=h).status_code == 404


def test_each_user_has_their_own_favorites():
    one, two = make_user(), make_user()
    t = _track(f"Solo-{uuid.uuid4().hex[:6]}")
    client.put(f"/api/favorites/{t}", headers=one["headers"])
    assert t in _ids(one["headers"]) and t not in _ids(two["headers"])
    fav = client.get("/api/tracks", params={"favoritas": True, "limit": 1000}, headers=two["headers"])
    assert t not in [x["id"] for x in fav.json()]


def test_filter_favorites_combines_with_search_and_counts():
    me = make_user()
    h = me["headers"]
    tag = uuid.uuid4().hex[:6]
    ids = [_track(f"Fav {i} {tag}") for i in range(3)]
    other = _track(f"Outra {tag}")
    for i in ids[:2]:
        client.put(f"/api/favorites/{i}", headers=h)
    r = client.get("/api/tracks", params={"favoritas": True, "q": tag}, headers=h)
    assert sorted(x["id"] for x in r.json()) == sorted(ids[:2]) and r.headers["X-Total-Count"] == "2"
    paged = client.get("/api/tracks", params={"favoritas": True, "q": tag, "limit": 1}, headers=h)
    assert len(paged.json()) == 1 and paged.headers["X-Total-Count"] == "2"
    # sem o filtro, vêm todas as que casam com a busca
    assert client.get("/api/tracks", params={"q": tag}, headers=h).headers["X-Total-Count"] == "4"
    assert other not in [x["id"] for x in r.json()]


def test_trashed_track_leaves_favorites_and_returns_on_restore():
    me = make_user()
    h = me["headers"]
    t = _track(f"Lixo-{uuid.uuid4().hex[:6]}")
    client.put(f"/api/favorites/{t}", headers=h)
    _set_deleted(t, True)
    assert t not in _ids(h)
    assert client.put(f"/api/favorites/{t}", headers=h).status_code == 404  # na lixeira não se favorita
    _set_deleted(t, False)
    assert t in _ids(h)


def test_deleting_a_user_removes_their_favorites():
    from app.services.permissions import ROLE_ADMIN  # noqa: F401

    adm = make_user("admin")
    victim = make_user()
    t = _track(f"Bye-{uuid.uuid4().hex[:6]}")
    client.put(f"/api/favorites/{t}", headers=victim["headers"])
    assert client.delete(f"/api/users/{victim['id']}", headers=adm["headers"]).status_code == 204
    db = SessionLocal()
    try:
        assert db.query(models.Favorite).filter(models.Favorite.user_id == victim["id"]).count() == 0
    finally:
        db.close()
