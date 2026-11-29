import os
import tempfile
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.scanner import extract_metadata
from tests.media import make_audio, needs_ffmpeg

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


def only_track() -> dict:
    (t,) = client.get("/api/tracks").json()
    return t


@pytest.mark.parametrize("fmt", ["mp3", "flac", "m4a", "ogg", "wav"])
def test_edit_writes_tags_to_file_and_db(music_dir, fmt):
    path = f"{music_dir}/faixa.{fmt}"
    make_audio(path, title="Antigo", artist="Artista Velho", album="Álbum Velho")
    scan(music_dir)
    t = only_track()
    assert (t["titulo"], t["artista_nome"], t["album_titulo"]) == ("Antigo", "Artista Velho", "Álbum Velho")

    res = client.patch(
        f"/api/tracks/{t['id']}/metadata",
        json={
            "titulo": "Novo Título",
            "artista": "Beyoncé",
            "album": "Disco Novo",
            "album_artista": "Vários",
            "numero_faixa": 7,
            "genero": "Pop",
            "ano": 2021,
        },
    )
    assert res.status_code == 200, res.text
    r = res.json()
    assert (r["titulo"], r["artista_nome"], r["album_titulo"], r["album_artista_nome"]) == (
        "Novo Título", "Beyoncé", "Disco Novo", "Vários",
    )
    assert (r["numero_faixa"], r["genero"], r["ano"]) == (7, "Pop", 2021)

    # O arquivo físico foi alterado: lê direto do disco
    meta = extract_metadata(path)
    assert meta["titulo"] == "Novo Título" and meta["artista"] == "Beyoncé"
    assert meta["album"] == "Disco Novo" and meta["album_artista"] == "Vários"
    assert (meta["numero_faixa"], meta["genero"], meta["ano"]) == (7, "Pop", 2021)

    # Nenhum temporário sobrou e um novo scan não vê nada de novo
    assert os.listdir(music_dir) == [f"faixa.{fmt}"]
    st = scan(music_dir)
    assert (st["added"], st["updated"], st["unchanged"]) == (0, 0, 1)
    assert client.get("/api/tracks", params={"q": "beyonce"}).json()[0]["id"] == t["id"]


def test_partial_edit_keeps_other_fields_and_clearing_falls_back(music_dir):
    path = f"{music_dir}/01 - Nome do Arquivo.mp3"
    make_audio(path, title="Com Tag", artist="Fulano", album="Disco", genre="Rock")
    scan(music_dir)
    t = only_track()

    r = client.patch(f"/api/tracks/{t['id']}/metadata", json={"genero": "Jazz"}).json()
    assert (r["genero"], r["titulo"], r["artista_nome"], r["album_titulo"]) == ("Jazz", "Com Tag", "Fulano", "Disco")

    # Apagar tags: voltam os fallbacks do projeto (nome do arquivo / "Desconhecido")
    r = client.patch(
        f"/api/tracks/{t['id']}/metadata",
        json={"titulo": "", "artista": None, "album": None, "genero": None},
    ).json()
    assert r["titulo"] == "Nome do Arquivo"
    assert r["artista_nome"] == "Artista Desconhecido" and r["album_titulo"] == "Álbum Desconhecido"
    assert r["genero"] is None
    meta = extract_metadata(path)
    assert meta["genero"] is None and meta["artista"] == "Artista Desconhecido"


def test_same_album_and_album_artist_share_one_album(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="A", artist="Um", freq=300)
    make_audio(f"{music_dir}/b.mp3", title="B", artist="Dois", freq=500)
    scan(music_dir)
    ids = [t["id"] for t in client.get("/api/tracks").json()]
    for tid in ids:
        r = client.patch(
            f"/api/tracks/{tid}/metadata", json={"album": "Coletânea", "album_artista": "Vários Artistas"}
        )
        assert r.status_code == 200
    tracks = client.get("/api/tracks").json()
    assert len({t["album_id"] for t in tracks}) == 1  # mesmo álbum
    assert {t["artista_nome"] for t in tracks} == {"Um", "Dois"}  # artistas das faixas preservados


def test_edit_resets_file_hashes(music_dir):
    make_audio(f"{music_dir}/a.flac", title="A")
    scan(music_dir)
    t = only_track()
    assert t["partial_hash"]  # calculado na detecção
    r = client.patch(f"/api/tracks/{t['id']}/metadata", json={"titulo": "B"}).json()
    assert r["partial_hash"] is None and r["file_hash"] is None  # bytes mudaram


def test_edit_errors(music_dir):
    make_audio(f"{music_dir}/a.mp3", title="A")
    scan(music_dir)
    t = only_track()
    url = f"/api/tracks/{t['id']}/metadata"
    assert client.patch("/api/tracks/999999/metadata", json={"titulo": "x"}).status_code == 404
    assert client.patch(url, json={}).status_code == 400
    assert client.patch(url, json={"ano": 99999}).status_code == 422
    assert client.patch(url, json={"numero_faixa": 0}).status_code == 422
    assert client.patch(url, json={"campo_inexistente": "x"}).status_code == 422

    os.remove(f"{music_dir}/a.mp3")  # arquivo sumiu fora do app
    assert client.patch(url, json={"titulo": "x"}).status_code == 409


def test_corrupt_file_is_untouched_on_write_failure(music_dir):
    path = f"{music_dir}/ruim.mp3"
    make_audio(path, title="Boa")
    scan(music_dir)
    t = only_track()
    with open(path, "wb") as f:  # vira "áudio" inválido para o mutagen
        f.write(b"nao sou um mp3")
    before = open(path, "rb").read()
    r = client.patch(f"/api/tracks/{t['id']}/metadata", json={"titulo": "X"})
    # id3 aceita qualquer bytes e cria o cabeçalho: o importante é não deixar lixo nem corromper o banco
    assert r.status_code in (200, 422)
    assert os.listdir(music_dir) == ["ruim.mp3"]
    if r.status_code == 422:
        assert open(path, "rb").read() == before


def test_bulk_update_writes_all_files_and_reports_failures(music_dir):
    from app.services.scanner import extract_metadata

    for i, fmt in enumerate(["mp3", "flac", "wav"]):
        make_audio(f"{music_dir}/f{i}.{fmt}", title=f"T{i}", artist="Velho", album="Disco Velho", genre="Rock")
    scan(music_dir)
    tracks = client.get("/api/tracks").json()
    ids = [t["id"] for t in tracks]
    # um arquivo some do disco e um id nem existe: só esses falham
    gone = next(t for t in tracks if t["caminho_arquivo"].endswith("f1.flac"))
    os.remove(gone["caminho_arquivo"])

    res = client.post(
        "/api/tracks/bulk-metadata",
        json={"ids": ids + [999999, ids[0]], "artista": "Beyoncé", "album": "Disco Novo", "ano": 2020, "genero": None},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["updated"] == 2
    assert {f["id"] for f in body["failed"]} == {gone["id"], 999999}

    for t in client.get("/api/tracks").json():
        if t["id"] == gone["id"]:
            assert t["artista_nome"] == "Velho"  # a que falhou não foi alterada no banco
            continue
        assert (t["artista_nome"], t["album_titulo"], t["ano"], t["genero"]) == ("Beyoncé", "Disco Novo", 2020, None)
        m = extract_metadata(t["caminho_arquivo"])  # gravado de verdade no arquivo
        assert (m["artista"], m["album"], m["ano"]) == ("Beyoncé", "Disco Novo", 2020)
        assert m["titulo"] in ("T0", "T2")  # o título de cada faixa ficou intacto

    # genero=null apagou a tag; auditoria registrou uma entrada do lote
    entry = client.get("/api/audit", params={"action": "metadata_bulk_updated"}).json()["items"][0]
    assert entry["detail"] == {"campos": ["album", "ano", "artista", "genero"], "atualizadas": 2, "falhas": 2}


def test_bulk_update_validation(music_dir):
    assert client.post("/api/tracks/bulk-metadata", json={"ids": [1]}).status_code == 400
    assert client.post("/api/tracks/bulk-metadata", json={"ids": [], "genero": "x"}).status_code == 422
    assert client.post("/api/tracks/bulk-metadata", json={"ids": list(range(201)), "genero": "x"}).status_code == 422
    assert client.post("/api/tracks/bulk-metadata", json={"ids": [1], "titulo": "x"}).status_code == 422  # título não é de lote
