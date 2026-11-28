import os
import shutil
import tempfile
import time

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from tests.test_duplicates import write_wav

pytestmark = pytest.mark.usefixtures("clean_db")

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
        write_wav(f"{d}/Artista/Disco/01.wav", 100)
        write_wav(f"{d}/solta.wav", 900, seconds=2.0)
        scan(d)
        yield d


def track_by_path(suffix: str) -> dict:
    return next(t for t in client.get("/api/tracks").json() if t["caminho_arquivo"].endswith(suffix))


def trash_files() -> list:
    d = get_settings().TRASH_DIR
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def test_delete_moves_to_trash_never_deletes(music_dir):
    t = track_by_path("01.wav")
    res = client.delete(f"/api/tracks/{t['id']}")
    assert res.status_code == 200
    item = res.json()
    assert item["track_id"] == t["id"] and item["arquivo_na_lixeira"] is True
    assert item["caminho_original"].endswith("01.wav")

    assert not os.path.exists(f"{music_dir}/Artista/Disco/01.wav")
    (name,) = trash_files()
    assert name.endswith("_01.wav")  # <timestamp>_<nome_original>
    assert all(x["id"] != t["id"] for x in client.get("/api/tracks").json())
    assert client.get(f"/api/stream/{t['id']}").status_code == 404
    assert [i["id"] for i in client.get("/api/trash").json()] == [item["id"]]
    assert client.delete(f"/api/tracks/{t['id']}").status_code == 404  # já está na lixeira


def test_restore_puts_file_back_and_recreates_folders(music_dir):
    t = track_by_path("01.wav")
    item = client.delete(f"/api/tracks/{t['id']}").json()
    shutil.rmtree(f"{music_dir}/Artista")  # a pasta original deixou de existir

    res = client.post(f"/api/trash/{item['id']}/restore")
    assert res.status_code == 200
    assert res.json() == {"track_id": t["id"], "caminho_arquivo": t["caminho_arquivo"], "renomeado": False}
    assert os.path.isfile(f"{music_dir}/Artista/Disco/01.wav")
    assert trash_files() == []
    assert client.get("/api/trash").json() == []
    assert any(x["id"] == t["id"] for x in client.get("/api/tracks").json())
    assert client.get(f"/api/stream/{t['id']}").status_code == 200

    db = SessionLocal()
    try:
        a = db.get(models.TrashedItem, item["id"])
        assert a.acao == "restored" and a.data_restauracao is not None
    finally:
        db.close()
    assert client.post(f"/api/trash/{item['id']}/restore").status_code == 409  # já restaurado


def test_restore_never_overwrites_occupied_path(music_dir):
    t = track_by_path("solta.wav")
    item = client.delete(f"/api/tracks/{t['id']}").json()
    write_wav(f"{music_dir}/solta.wav", 5, seconds=3.0)  # outro arquivo ocupou o lugar
    before = open(f"{music_dir}/solta.wav", "rb").read()

    res = client.post(f"/api/trash/{item['id']}/restore").json()
    assert res["renomeado"] is True and res["caminho_arquivo"].endswith("solta (restaurada).wav")
    assert open(f"{music_dir}/solta.wav", "rb").read() == before  # intacto
    assert os.path.isfile(f"{music_dir}/solta (restaurada).wav")


def test_purge_deletes_file_but_keeps_audit(music_dir):
    t = track_by_path("01.wav")
    item = client.delete(f"/api/tracks/{t['id']}").json()
    assert client.delete(f"/api/trash/{item['id']}").status_code == 204
    assert trash_files() == []
    assert client.get("/api/trash").json() == []

    db = SessionLocal()
    try:
        assert db.get(models.TrashedItem, item["id"]).acao == "purged"
        tomb = db.get(models.Track, t["id"])
        assert tomb.is_deleted is True and tomb.file_hash is None and tomb.fingerprint is None
    finally:
        db.close()
    assert client.delete(f"/api/trash/{item['id']}").status_code == 409
    assert client.post(f"/api/trash/{item['id']}/restore").status_code == 409
    assert client.delete("/api/trash/999999").status_code == 404
    assert client.post("/api/trash/999999/restore").status_code == 404


def test_purge_tolerates_file_already_gone(music_dir):
    t = track_by_path("01.wav")
    item = client.delete(f"/api/tracks/{t['id']}").json()
    for f in os.listdir(get_settings().TRASH_DIR):
        os.remove(os.path.join(get_settings().TRASH_DIR, f))
    assert client.get("/api/trash").json()[0]["arquivo_na_lixeira"] is False
    assert client.post(f"/api/trash/{item['id']}/restore").status_code == 409  # nada para restaurar
    assert client.delete(f"/api/trash/{item['id']}").status_code == 204  # mas dá para limpar o registro


def test_tampered_trash_path_cannot_touch_files_outside_trash(music_dir):
    t = track_by_path("01.wav")
    item = client.delete(f"/api/tracks/{t['id']}").json()
    victim = f"{music_dir}/solta.wav"
    rel = os.path.relpath(victim, get_settings().TRASH_DIR)  # "../../…/solta.wav"
    db = SessionLocal()
    try:
        db.get(models.TrashedItem, item["id"]).caminho_trash = rel
        db.commit()
    finally:
        db.close()

    assert client.delete(f"/api/trash/{item['id']}").status_code == 409
    assert client.post(f"/api/trash/{item['id']}/restore").status_code == 409
    assert os.path.isfile(victim)  # nada fora da lixeira foi apagado nem movido


def test_delete_missing_file_is_409_and_changes_nothing(music_dir):
    t = track_by_path("01.wav")
    os.remove(f"{music_dir}/Artista/Disco/01.wav")
    assert client.delete(f"/api/tracks/{t['id']}").status_code == 409
    assert client.get("/api/trash").json() == []
    assert client.get(f"/api/tracks/{t['id']}").status_code == 200  # continua no catálogo


def test_deleting_an_original_unlinks_its_duplicates(music_dir):
    shutil.copy(f"{music_dir}/solta.wav", f"{music_dir}/solta_copia.wav")
    scan(music_dir)
    (g,) = client.get("/api/duplicates").json()
    client.delete(f"/api/tracks/{g['original']['id']}")
    dup_id = g["duplicates"][0]["id"]
    assert client.get(f"/api/tracks/{dup_id}").json()["duplicate_of_id"] is None
    assert client.get("/api/duplicates").json() == []  # sem original, sem grupo
