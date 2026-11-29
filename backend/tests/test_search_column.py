"""Busca por coluna normalizada (`busca`): sem acentos, com curingas escapados, mantida nas edições."""
import uuid

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services.scanner import apply_meta

client = TestClient(app)


def _meta(titulo, artista, album):
    return {
        "titulo": titulo, "artista": artista, "album": album, "album_artista": None,
        "numero_faixa": None, "genero": None, "ano": None, "formato": "mp3",
        "duracao_segundos": 1.0, "bitrate": 128, "tamanho_bytes": 1, "mtime": 1.0,
    }


def _add(titulo, artista, album):
    tag = uuid.uuid4().hex
    db = SessionLocal()
    try:
        t = models.Track(caminho_arquivo=f"s/{tag}.mp3", is_deleted=False)
        apply_meta(db, t, _meta(titulo, artista, album))
        db.add(t)
        db.commit()
        return t.id
    finally:
        db.close()


def test_accent_insensitive_in_all_lists():
    tag = uuid.uuid4().hex[:6]
    _add(f"Coração {tag}", f"Beyoncé {tag}", f"Ágætis {tag}")
    for path in ("/api/tracks", "/api/artists", "/api/albums"):
        for q in (f"coracao {tag}", f"CORAÇÃO {tag}") if path == "/api/tracks" else (f"beyonce {tag}", f"BEYONCÉ {tag}") if path == "/api/artists" else (f"agaetis {tag}".replace("ae", "æ"), f"ágætis {tag}"):
            res = client.get(path, params={"q": q})
            assert res.status_code == 200
            assert len(res.json()) >= 1, (path, q)


def test_like_wildcards_are_literal():
    tag = uuid.uuid4().hex[:6]
    _add(f"100% real {tag}", f"Artista {tag}", f"Álbum {tag}")
    _add(f"1000 real {tag}", f"Artista {tag}", f"Álbum {tag}")
    assert len(client.get("/api/tracks", params={"q": f"100% real {tag}"}).json()) == 1
    assert len(client.get("/api/tracks", params={"q": f"100_ real {tag}"}).json()) == 0
    assert client.get("/api/tracks", params={"q": "%"}).headers["X-Total-Count"] != ""


def test_edit_updates_search_column():
    tag = uuid.uuid4().hex[:6]
    tid = _add(f"Antes {tag}", f"Velho {tag}", f"Disco {tag}")
    db = SessionLocal()
    try:
        t = db.get(models.Track, tid)
        apply_meta(db, t, _meta(f"Depois {tag}", f"Novo Ártista {tag}", f"Disco {tag}"))
        db.commit()
    finally:
        db.close()
    assert client.get("/api/tracks", params={"q": f"velho {tag}"}).json() == []
    assert len(client.get("/api/tracks", params={"q": f"novo artista {tag}"}).json()) == 1


def test_total_count_header_matches_filter():
    tag = uuid.uuid4().hex[:6]
    for i in range(3):
        _add(f"Faixa{i} {tag}", f"Artista {tag}", f"Álbum {tag}")
    res = client.get("/api/tracks", params={"q": tag, "limit": 2})
    assert len(res.json()) == 2
    assert res.headers["X-Total-Count"] == "3"
