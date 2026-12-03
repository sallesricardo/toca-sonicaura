"""Ordenação por uso: "tocadas" (contagem) e "recentes" (última reprodução); sem reprodução fica no fim."""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from tests.test_track_info import _track

client = TestClient(app)


def _ids(sort: str, order: str, ids):
    r = client.get("/api/tracks", params={"sort": sort, "order": order, "ids": ",".join(map(str, ids))})
    assert r.status_code == 200
    return [t["id"] for t in r.json()]


def test_sort_by_play_count_and_recency_puts_unplayed_last():
    tag = uuid.uuid4().hex[:6]
    a, b, c = (_track(f"/nao/sp-{tag}-{i}.mp3") for i in range(3))  # a: 1 vez (recente), b: 3 vezes (antiga), c: nunca
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        db.add(models.TrackPlay(user_id=None, track_id=a, played_at=now))
        for d in (10, 11, 12):
            db.add(models.TrackPlay(user_id=None, track_id=b, played_at=now - timedelta(days=d)))
        db.commit()
    finally:
        db.close()
    ids = [a, b, c]
    assert _ids("tocadas", "desc", ids) == [b, a, c]
    assert _ids("tocadas", "asc", ids) == [a, b, c]
    assert _ids("recentes", "desc", ids) == [a, b, c]
    assert _ids("recentes", "asc", ids) == [b, a, c]
    assert client.get("/api/tracks", params={"sort": "tocadas", "limit": 5}).headers["X-Total-Count"]
