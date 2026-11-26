import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "toca-sonicaura"


def test_create_and_list_track():
    track_payload = {
        "titulo": "Speak to Me",
        "caminho_arquivo": "Pink Floyd/The Dark Side of the Moon/01 - Speak to Me.mp3",
        "formato": "mp3",
        "numero_faixa": 1,
        "ano": 1973,
    }
    create_res = client.post("/api/tracks", json=track_payload)
    assert create_res.status_code == 201
    track = create_res.json()
    assert track["titulo"] == "Speak to Me"
    assert track["is_deleted"] is False
    assert track["is_duplicate_resolved"] is False
    track_id = track["id"]

    # List tracks
    list_res = client.get("/api/tracks")
    assert list_res.status_code == 200
    tracks = list_res.json()
    assert any(t["id"] == track_id for t in tracks)

    # Get single track
    get_res = client.get(f"/api/tracks/{track_id}")
    assert get_res.status_code == 200
    assert get_res.json()["titulo"] == "Speak to Me"
