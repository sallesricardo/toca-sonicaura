"""MusicBrainz: busca de candidatos e capa. A rede é sempre simulada (nenhum teste fala com a internet)."""
import io
import urllib.error

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services import musicbrainz
from tests.test_track_info import _track

client = TestClient(app)

REL = "11111111-2222-3333-4444-555555555555"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32

PAYLOAD = {
    "recordings": [
        {
            "id": "rec-1", "score": 100, "title": "Informada", "length": 215000,
            "artist-credit": [{"name": "Banda Info", "joinphrase": " feat. "}, {"name": "Convidada", "joinphrase": ""}],
            "tags": [{"name": "rock", "count": 1}, {"name": "indie rock", "count": 5}],
            "releases": [
                {"id": "r-single", "title": "Single", "status": "Official", "date": "1999-05-01"},
                {"id": REL, "title": "Disco Info", "status": "Bootleg", "date": "2001-03-10",
                 "media": [{"track": [{"number": "3", "title": "Informada"}]}]},
            ],
        },
        {"id": "rec-2", "score": 80, "title": "Informada (live)", "artist-credit": [{"artist": {"name": "Outra"}}], "releases": []},
        {"title": "sem id"},
    ]
}


@pytest.fixture(autouse=True)
def enabled(monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "MUSICBRAINZ_ENABLED", True)
    monkeypatch.setattr(cfg, "MUSICBRAINZ_CONTACT", "teste@example.org")
    musicbrainz._cache.clear()
    yield
    musicbrainz._cache.clear()


def test_parse_prefers_release_with_the_current_album_and_joins_credits():
    c = musicbrainz.parse_candidates(PAYLOAD, "Disco Info")
    assert [x["recording_id"] for x in c] == ["rec-1", "rec-2"]  # sem id é ignorado
    first = c[0]
    assert first["release_id"] == REL and first["album"] == "Disco Info"
    assert first["artista"] == "Banda Info feat. Convidada"
    assert (first["ano"], first["numero_faixa"], first["genero"], first["duracao_segundos"]) == (2001, 3, "Indie Rock", 215.0)
    assert c[1]["release_id"] is None and c[1]["artista"] == "Outra"
    # sem álbum conhecido: prefere o lançamento oficial
    assert musicbrainz.parse_candidates(PAYLOAD, None)[0]["release_id"] == "r-single"
    assert musicbrainz.parse_candidates(None, None) == []


def test_query_escapes_quotes():
    assert musicbrainz._query('Ela "diz"', "A\\B", None) == 'recording:"Ela \\"diz\\"" AND artist:"A\\\\B"'


def test_disabled_or_without_contact_is_unavailable(monkeypatch):
    tid = _track("/nao/importa.mp3")
    monkeypatch.setattr(get_settings(), "MUSICBRAINZ_ENABLED", False)
    assert client.get(f"/api/musicbrainz/tracks/{tid}").status_code == 503
    monkeypatch.setattr(get_settings(), "MUSICBRAINZ_ENABLED", True)
    monkeypatch.setattr(get_settings(), "MUSICBRAINZ_CONTACT", " ")
    r = client.get(f"/api/musicbrainz/tracks/{tid}")
    assert r.status_code == 503 and "MUSICBRAINZ_CONTACT" in r.json()["detail"]
    assert client.get("/api/health").json()["musicbrainz_enabled"] is True


def test_search_route_uses_track_data_caches_and_retries_without_album(monkeypatch):
    urls = []

    def fake(url):
        urls.append(url)
        return {"recordings": []} if "release%3A" in url else PAYLOAD

    monkeypatch.setattr(musicbrainz, "_get_json", fake)
    tid = _track("/nao/importa.mp3")
    body = client.get(f"/api/musicbrainz/tracks/{tid}").json()
    assert [c["recording_id"] for c in body["candidatos"]] == ["rec-1", "rec-2"]
    assert len(urls) == 2 and "Informada" in urls[0] and "Banda+Info" in urls[0]  # 1ª com o álbum, 2ª sem
    client.get(f"/api/musicbrainz/tracks/{tid}")
    assert len(urls) == 2  # segunda busca veio do cache
    assert client.get("/api/musicbrainz/tracks/999999").status_code == 404


def test_cover_is_saved_for_the_album_and_validated(monkeypatch):
    tid = _track("/nao/importa2.mp3")
    monkeypatch.setattr(musicbrainz, "_get_image", lambda url: PNG)
    assert client.post(f"/api/musicbrainz/tracks/{tid}/cover", json={"release_id": REL}).status_code == 204
    db = SessionLocal()
    try:
        album = db.get(models.Track, tid).album
        assert album.capa_caminho and album.capa_caminho.endswith(".png") and album.capa_verificada
    finally:
        db.close()
    assert client.post(f"/api/musicbrainz/tracks/{tid}/cover", json={"release_id": "../x"}).status_code == 422
    monkeypatch.setattr(musicbrainz, "_get_image", lambda url: b"<html>nao e imagem</html>")
    assert client.post(f"/api/musicbrainz/tracks/{tid}/cover", json={"release_id": REL}).status_code == 422


def test_http_errors_become_friendly_503_or_404(monkeypatch):
    monkeypatch.setattr(musicbrainz, "MIN_INTERVAL", 0)

    def boom(code):
        def _open(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(b""))
        return _open

    monkeypatch.setattr(musicbrainz.urllib.request, "urlopen", boom(503))
    with pytest.raises(musicbrainz.Unavailable):
        musicbrainz._http_get("https://x.example/", "application/json", 100)
    monkeypatch.setattr(musicbrainz.urllib.request, "urlopen", boom(404))
    with pytest.raises(musicbrainz.NotFound):
        musicbrainz._http_get("https://x.example/", "application/json", 100)

    def offline(req, timeout=0):
        raise urllib.error.URLError("sem rede")

    monkeypatch.setattr(musicbrainz.urllib.request, "urlopen", offline)
    with pytest.raises(musicbrainz.Unavailable):
        musicbrainz._http_get("https://x.example/", "application/json", 100)


# --- AcoustID ----------------------------------------------------------------------------------------

ACOUSTID = {
    "status": "ok",
    "results": [
        {"id": "a1", "score": 0.97, "recordings": [{
            "id": "rec-9", "title": "Informada", "duration": 215,
            "artists": [{"name": "Banda Info", "joinphrase": ""}],
            "releasegroups": [{"title": "Disco Info", "releases": [
                {"id": REL, "title": "Disco Info", "date": {"year": 2001}, "mediums": [{"position": 1, "tracks": [{"position": 3}]}]},
            ]}],
        }]},
        {"id": "a2", "score": 0.61, "recordings": [
            {"id": "rec-9", "title": "Informada", "releasegroups": []},  # repetida com nota menor: some
            {"id": "rec-8", "title": "Outra", "artists": [{"name": "X"}], "releasegroups": []},
        ]},
    ],
}


def test_parse_acoustid_orders_by_score_and_dedupes():
    c = musicbrainz.parse_acoustid(ACOUSTID, "Disco Info")
    assert [(x["recording_id"], x["score"]) for x in c] == [("rec-9", 97), ("rec-8", 61)]
    assert (c[0]["release_id"], c[0]["ano"], c[0]["numero_faixa"], c[0]["artista"], c[0]["genero"]) == (REL, 2001, 3, "Banda Info", None)
    assert musicbrainz.parse_acoustid({"results": []}, None) == [] and musicbrainz.parse_acoustid(None, None) == []


def test_identify_route_computes_and_stores_the_fingerprint_once(monkeypatch):
    from app.services import fingerprint

    cfg = get_settings()
    tid = _track("/nao/importa3.mp3")
    # sem chave: desligado (e o health não oferece)
    assert client.get(f"/api/musicbrainz/tracks/{tid}/acoustid").status_code == 503
    assert client.get("/api/health").json()["acoustid_enabled"] is False

    monkeypatch.setattr(cfg, "ACOUSTID_API_KEY", "chave-teste")
    monkeypatch.setattr(fingerprint, "is_available", lambda: False)
    assert client.get(f"/api/musicbrainz/tracks/{tid}/acoustid").status_code == 503  # sem fpcalc

    calls, sent = [], []
    monkeypatch.setattr(fingerprint, "is_available", lambda: True)
    monkeypatch.setattr(fingerprint, "compute_fingerprint", lambda path: calls.append(path) or "AQADtFAKE")
    monkeypatch.setattr(musicbrainz, "_get_json", lambda url, data=None: sent.append((url, data)) or ACOUSTID)
    assert client.get("/api/health").json()["acoustid_enabled"] is True
    body = client.get(f"/api/musicbrainz/tracks/{tid}/acoustid").json()
    assert [c["recording_id"] for c in body["candidatos"]] == ["rec-9", "rec-8"]
    url, data = sent[0]
    assert url == cfg.ACOUSTID_URL and b"client=chave-teste" in data and b"fingerprint=AQADtFAKE" in data and b"duration=1" in data

    db = SessionLocal()
    try:
        assert db.get(models.Track, tid).fingerprint == "AQADtFAKE"
    finally:
        db.close()
    musicbrainz._cache.clear()
    client.get(f"/api/musicbrainz/tracks/{tid}/acoustid")
    assert len(calls) == 1  # a segunda vez usa a impressão já guardada


def test_identify_maps_api_error_and_missing_duration(monkeypatch):
    from app.services import fingerprint

    cfg = get_settings()
    monkeypatch.setattr(cfg, "ACOUSTID_API_KEY", "chave-teste")
    monkeypatch.setattr(fingerprint, "is_available", lambda: True)
    monkeypatch.setattr(fingerprint, "compute_fingerprint", lambda path: "AQADx")
    tid = _track("/nao/importa4.mp3")
    monkeypatch.setattr(musicbrainz, "_get_json", lambda url, data=None: {"status": "error", "error": {"code": 4}})
    r = client.get(f"/api/musicbrainz/tracks/{tid}/acoustid")
    assert r.status_code == 503 and "ACOUSTID_API_KEY" in r.json()["detail"]
    with pytest.raises(musicbrainz.Invalid):
        musicbrainz.identify_by_fingerprint("AQADx", 0, None)


# --- Letras (LRCLIB) ---------------------------------------------------------------------------------

LRC = {"id": 7, "trackName": "Informada", "duration": 1, "instrumental": False,
       "plainLyrics": "Primeira linha\nSegunda linha", "syncedLyrics": "[00:01.00] Primeira linha\n[00:03.50] Segunda linha"}


@pytest.fixture
def lyrics_on(monkeypatch):
    from app.services import lrclib

    monkeypatch.setattr(get_settings(), "LRCLIB_ENABLED", True)
    return lrclib


def test_lyrics_disabled_stored_and_removed(monkeypatch):
    from app.services import lrclib

    tid = _track("/nao/importa5.mp3")
    assert client.get(f"/api/tracks/{tid}/lyrics").json() == {
        "disponivel": False, "plain": None, "synced": None, "instrumental": False, "fonte": None, "atualizado_em": None}
    assert client.post(f"/api/tracks/{tid}/lyrics/fetch").status_code == 503  # desligado
    assert client.get("/api/health").json()["lyrics_enabled"] is False

    monkeypatch.setattr(get_settings(), "LRCLIB_ENABLED", True)
    seen = []
    monkeypatch.setattr(lrclib, "get_json", lambda url, data=None: seen.append(url) or LRC)
    assert client.get("/api/health").json()["lyrics_enabled"] is True
    r = client.post(f"/api/tracks/{tid}/lyrics/fetch")
    assert r.status_code == 200 and r.json()["plain"].startswith("Primeira") and "[00:03.50]" in r.json()["synced"]
    assert "/get?" in seen[0] and "track_name=Informada" in seen[0] and "artist_name=Banda+Info" in seen[0] and "duration=1" in seen[0]
    assert client.get(f"/api/tracks/{tid}/lyrics").json()["disponivel"] is True  # ficou guardada
    assert client.delete(f"/api/tracks/{tid}/lyrics").status_code == 204
    assert client.get(f"/api/tracks/{tid}/lyrics").json()["disponivel"] is False
    assert client.get("/api/tracks/999999/lyrics").status_code == 404


def test_lyrics_falls_back_to_search_checks_duration_and_reports_missing(lyrics_on, monkeypatch):
    def fake(url, data=None):
        if "/get?" in url:
            raise musicbrainz.NotFound("x")
        return [
            {"duration": 300, "plainLyrics": "outra gravação (longa)"},
            {"duration": 2, "plainLyrics": "", "syncedLyrics": ""},  # vazia: ignorada
            {"duration": 2, "instrumental": True},
        ]

    monkeypatch.setattr(lyrics_on, "get_json", fake)
    found = lyrics_on.find_lyrics("Informada", "Banda Info", None, 1.0)
    assert found == {"plain": None, "synced": None, "instrumental": True}

    monkeypatch.setattr(lyrics_on, "get_json", lambda url, data=None: [])
    assert lyrics_on.find_lyrics("Informada", "Banda Info", None, 1.0) is None
    tid = _track("/nao/importa6.mp3")
    assert client.post(f"/api/tracks/{tid}/lyrics/fetch").status_code == 404
