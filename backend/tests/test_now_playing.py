import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services import now_playing
from app.services.scanner import apply_meta

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clear():
    now_playing.clear()
    yield
    now_playing.clear()


def _track(titulo="Halo", artista="Beyoncé") -> int:
    db = SessionLocal()
    try:
        t = models.Track(caminho_arquivo=f"np/{uuid.uuid4().hex}.mp3", is_deleted=False)
        apply_meta(db, t, {
            "titulo": titulo, "artista": artista, "album": "Álbum", "album_artista": None,
            "numero_faixa": None, "genero": None, "ano": None, "formato": "mp3",
            "duracao_segundos": 200.0, "bitrate": 128, "tamanho_bytes": 1, "mtime": 1.0,
        })
        db.add(t)
        db.commit()
        return t.id
    finally:
        db.close()


def beat(device, track_id, play_id="p1", playing=True, position=10, name="Firefox · Android"):
    return client.put("/api/now-playing", json={
        "device_id": device, "device_name": name, "track_id": track_id, "play_id": play_id,
        "playing": playing, "position": position, "duration": 200,
    })


def plays(tag):
    items = client.get("/api/audit", params={"action": "track_played", "q": "", "limit": 200}).json()["items"]
    return [i for i in items if tag in (i["target"] or "")]


def test_other_device_sees_what_is_playing_and_own_is_excluded():
    tag = uuid.uuid4().hex[:6]
    tid = _track(f"Música {tag}")
    phone, desktop = f"phone-{tag}", f"desktop-{tag}"
    assert beat(phone, tid).status_code == 204

    seen = client.get("/api/now-playing", params={"exclude": desktop}).json()
    assert len(seen) == 1
    assert seen[0]["device_name"] == "Firefox · Android" and seen[0]["playing"] is True
    assert seen[0]["track"]["titulo"] == f"Música {tag}" and seen[0]["track"]["artista_nome"] == "Beyoncé"
    assert seen[0]["position"] >= 10
    assert client.get("/api/now-playing", params={"exclude": phone}).json() == []


def test_play_is_audited_once_per_play_id_not_per_heartbeat_or_pause():
    tag = uuid.uuid4().hex[:6]
    tid = _track(f"Faixa {tag}")
    dev = f"dev-{tag}"
    beat(dev, tid, "a", playing=False)            # carregada pausada: não conta
    assert plays(tag) == []
    beat(dev, tid, "a", playing=True)             # começou a tocar
    beat(dev, tid, "a", playing=True, position=15) # batimento
    beat(dev, tid, "a", playing=False, position=20)  # pausou
    beat(dev, tid, "a", playing=True, position=20)   # retomou: mesma execução
    assert len(plays(tag)) == 1
    beat(dev, tid, "b", playing=True, position=0)    # repetir uma / nova execução
    assert len(plays(tag)) == 2
    entry = plays(tag)[0]
    assert entry["target"].startswith(f"Faixa {tag} — Beyoncé")
    assert entry["detail"]["track_id"] == tid


def test_unknown_or_deleted_track_is_not_listed_or_audited():
    tag = uuid.uuid4().hex[:6]
    assert beat(f"dev-{tag}", 99999999).status_code == 204
    assert client.get("/api/now-playing").json() == []


def test_paused_stays_and_stale_playing_expires(monkeypatch):
    tag = uuid.uuid4().hex[:6]
    tid = _track(f"Pausa {tag}")
    beat(f"p-{tag}00", tid, playing=False)
    beat(f"q-{tag}00", tid, playing=True)
    real = now_playing.time.time
    monkeypatch.setattr(now_playing.time, "time", lambda: real() + 120)
    got = client.get("/api/now-playing").json()
    assert [g["device_id"] for g in got] == [f"p-{tag}00"]  # tocando sem batimento sumiu; pausado ficou


def test_requires_login_when_protected(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED_FOR_CHANGES", True)
    assert beat("dev-protegido", 1).status_code == 401
    assert client.get("/api/now-playing").status_code == 401


def test_validation():
    assert client.put("/api/now-playing", json={"device_id": "x", "playing": True}).status_code == 422
