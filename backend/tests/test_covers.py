import os
import tempfile
import time

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from tests.media import make_audio, make_jpeg, needs_ffmpeg

pytestmark = [pytest.mark.usefixtures("clean_db"), needs_ffmpeg]

client = TestClient(app)


def scan(d: str) -> dict:
    assert client.post("/api/scan", json={"music_dir": d}).status_code == 202
    for _ in range(600):
        st = client.get("/api/scan/status").json()
        if st["state"] != "running":
            assert st["state"] == "completed", st
            return st
        time.sleep(0.05)
    raise AssertionError("scan não terminou")


@pytest.fixture
def music_dir():
    with tempfile.TemporaryDirectory() as d:
        yield d


def tracks() -> list:
    return client.get("/api/tracks").json()


@pytest.mark.parametrize("fmt", ["mp3", "flac", "m4a"])
def test_embedded_cover_is_extracted_to_cache_and_served(music_dir, fmt):
    jpg = f"{music_dir}/capa.jpg.src"
    make_jpeg(f"{music_dir}/../_tmp_{fmt}.jpg")
    src = os.path.abspath(f"{music_dir}/../_tmp_{fmt}.jpg")
    try:
        make_audio(f"{music_dir}/a.{fmt}", cover=src, title="A", artist="X", album="Com Capa")
    finally:
        os.remove(src)
    scan(music_dir)

    (t,) = tracks()
    assert t["has_cover"] is True
    res = client.get(f"/api/albums/{t['album_id']}/cover")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/jpeg"
    assert res.content[:3] == b"\xff\xd8\xff"
    # a capa está no cache, não só no arquivo de áudio
    cached = os.listdir(get_settings().COVERS_DIR)
    assert len(cached) == 1 and cached[0].endswith(".jpg")


def test_external_cover_in_folder(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="A", artist="X", album="Álbum Pasta")
    make_jpeg(f"{music_dir}/Folder.JPG", color="blue")  # maiúsculas também valem
    scan(music_dir)
    (t,) = tracks()
    assert t["has_cover"] is True
    res = client.get(f"/api/albums/{t['album_id']}/cover")
    assert res.status_code == 200 and res.content[:3] == b"\xff\xd8\xff"


def test_cover_added_later_is_found_on_rescan(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="A", artist="X", album="Depois")
    scan(music_dir)
    assert tracks()[0]["has_cover"] is False
    make_jpeg(f"{music_dir}/cover.jpg")
    st = scan(music_dir)
    assert st["unchanged"] == 1  # a faixa nem foi reaberta
    assert tracks()[0]["has_cover"] is True


def test_unknown_album_gets_no_cover_and_endpoint_404s(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="Sem Álbum")  # sem tag de álbum
    make_jpeg(f"{music_dir}/cover.jpg")
    scan(music_dir)
    (t,) = tracks()
    assert t["album_titulo"] == "Álbum Desconhecido" and t["has_cover"] is False
    assert client.get(f"/api/albums/{t['album_id']}/cover").status_code == 404
    assert client.get("/api/albums/999999/cover").status_code == 404


def test_pre_existing_library_gets_covers_without_rereading_tracks(music_dir):
    """Bibliotecas indexadas antes desta fase (capa_verificada=False) ganham capa no próximo scan."""
    from app import models
    from app.database import SessionLocal

    make_audio(f"{music_dir}/a.mp3", title="A", artist="X", album="Antigo")
    make_jpeg(f"{music_dir}/cover.jpg")
    scan(music_dir)
    db = SessionLocal()
    try:  # simula o estado anterior à fase: sem capa e sem verificação
        for a in db.query(models.Album):
            a.capa_caminho, a.capa_verificada = None, False
        db.commit()
    finally:
        db.close()
    assert tracks()[0]["has_cover"] is False
    st = scan(music_dir)
    assert st["unchanged"] == 1
    assert tracks()[0]["has_cover"] is True


def test_editing_album_finds_cover_for_new_album(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="A", artist="X", album="Antes")
    scan(music_dir)
    t = tracks()[0]
    r = client.patch(f"/api/tracks/{t['id']}/metadata", json={"album": "Depois"}).json()
    assert r["album_id"] != t["album_id"]
    assert r["has_cover"] is False
