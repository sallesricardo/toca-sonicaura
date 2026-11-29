import os
import shutil
import subprocess
import tempfile
import time
import uuid
import wave
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services import fingerprint as fp
from app.services.duplicates import quality_key

pytestmark = pytest.mark.usefixtures("clean_db")

client = TestClient(app)


def wait_job(timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = client.get("/api/scan/status").json()
        if st["state"] != "running":
            return st
        time.sleep(0.05)
    raise AssertionError("job não terminou")


def write_wav(path: str, value: int, seconds: float = 1.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(value.to_bytes(2, "little", signed=True) * int(8000 * seconds))


@pytest.fixture
def music_dir():
    with tempfile.TemporaryDirectory() as d:
        yield d


def scan(d: str) -> dict:
    assert client.post("/api/scan", json={"music_dir": d}).status_code == 202
    st = wait_job()
    assert st["state"] == "completed", st
    return st


def groups() -> list:
    res = client.get("/api/duplicates")
    assert res.status_code == 200
    return res.json()


def three_files(d: str):
    """a e b idênticos (duplicatas por hash); c é diferente."""
    write_wav(f"{d}/a.wav", 100)
    write_wav(f"{d}/b.wav", 100)
    write_wav(f"{d}/c.wav", 900, seconds=2.0)


# ---------------------------------------------------------------- recomendação
def _t(id, formato, bitrate, **kw):
    return models.Track(id=id, titulo="x", caminho_arquivo="x", formato=formato, bitrate=bitrate, **kw)


def test_quality_key_ordering():
    flac = _t(1, "flac", 900)
    mp3_320 = _t(2, "mp3", 320)
    mp3_128 = _t(3, "mp3", 128)
    assert max([mp3_128, mp3_320, flac], key=quality_key) is flac
    assert max([mp3_128, mp3_320], key=quality_key) is mp3_320
    # mesmo formato/bitrate: mais metadados vence
    pobre = _t(4, "mp3", 320)
    rica = _t(5, "mp3", 320, ano=1999, numero_faixa=3, genero="Rock")
    assert max([pobre, rica], key=quality_key) is rica
    # empate total: a mais antiga (menor id) vence
    a, b = _t(6, "mp3", 320), _t(7, "mp3", 320)
    assert max([b, a], key=quality_key) is a


# -------------------------------------------------------------------- detecção
def test_hash_duplicates_detected(music_dir):
    three_files(music_dir)
    st = scan(music_dir)
    assert st["kind"] == "scan" and st["scanned"] == 3
    assert (st["duplicate_groups"], st["duplicate_tracks"]) == (1, 1)

    (g,) = groups()
    assert g["original"]["caminho_arquivo"].endswith("a.wav")
    (d,) = g["duplicates"]
    assert d["caminho_arquivo"].endswith("b.wav")
    assert d["duplicate_method"] == "hash" and d["duplicate_confidence"] == 1.0
    assert d["duplicate_of_id"] == g["original"]["id"]
    assert "fingerprint" not in d  # texto longo fica fora da API


def test_partial_hash_collision_is_not_duplicate(music_dir):
    """Mesmo início/fim/tamanho mas miolo diferente: hash completo desfaz o falso positivo."""
    write_wav(f"{music_dir}/a.wav", 100, seconds=10.0)
    shutil.copy(f"{music_dir}/a.wav", f"{music_dir}/b.wav")
    size = os.path.getsize(f"{music_dir}/b.wav")
    with open(f"{music_dir}/b.wav", "r+b") as f:  # altera só o miolo (fora dos 64KB das pontas)
        f.seek(size // 2)
        f.write(b"\x7f\x7f\x7f\x7f")
    scan(music_dir)
    assert groups() == []


def test_changed_file_resets_hashes_and_redetects(music_dir):
    three_files(music_dir)
    scan(music_dir)
    assert len(groups()) == 1
    time.sleep(0.02)
    write_wav(f"{music_dir}/b.wav", 555, seconds=3.0)  # b deixa de ser igual a a
    scan(music_dir)
    assert groups() == []


@pytest.mark.skipif(
    not fp.is_available() or shutil.which("ffmpeg") is None,
    reason="precisa de chromaprint e ffmpeg",
)
def test_fingerprint_matches_same_song_across_formats(music_dir, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_FINGERPRINT", True)
    src = "aevalsrc=0.4*sin(2*PI*(300+80*sin(2*PI*0.7*t))*t)+0.3*sin(2*PI*523*t)*sin(2*PI*2*t):d=20:s=22050"
    other = "aevalsrc=0.4*sin(2*PI*(200+50*sin(2*PI*0.3*t))*t)+0.3*sin(2*PI*330*t)*sin(2*PI*1*t):d=20:s=22050"

    def ff(*args):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)

    ff("-f", "lavfi", "-i", src, f"{music_dir}/song.flac")
    ff("-i", f"{music_dir}/song.flac", "-b:a", "128k", f"{music_dir}/song128.mp3")
    ff("-f", "lavfi", "-i", other, f"{music_dir}/other.flac")
    # cópia idêntica do MP3: liga-se ao FLAC só pela cadeia (mp3 -> flac)
    shutil.copy(f"{music_dir}/song128.mp3", f"{music_dir}/song128_copy.mp3")

    st = scan(music_dir)
    assert st["fingerprint_enabled"] is True
    (g,) = groups()
    assert g["original"]["formato"] == "flac"  # sem perdas é a recomendada
    assert g["original"]["caminho_arquivo"].endswith("song.flac")
    assert len(g["duplicates"]) == 2  # other.flac ficou de fora
    for d in g["duplicates"]:
        assert d["formato"] == "mp3"
        # nenhuma das duas é "idêntica" ao FLAC: o vínculo com a recomendada é acústico
        assert d["duplicate_method"] == "fingerprint"
        assert d["duplicate_confidence"] >= fp.SIMILARITY_THRESHOLD


# ------------------------------------------------------------------- resolução
def _ids(d):
    (g,) = groups()
    return g["original"]["id"], g["duplicates"][0]["id"]


def test_resolve_keep_moves_duplicate_to_trash(music_dir):
    three_files(music_dir)
    scan(music_dir)
    orig_id, dup_id = _ids(music_dir)

    res = client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "keep"})
    assert res.status_code == 200
    assert res.json() == {"action": "keep", "kept_track_id": orig_id, "trashed_track_id": dup_id}

    assert os.path.exists(f"{music_dir}/a.wav")
    assert not os.path.exists(f"{music_dir}/b.wav")  # saiu da biblioteca...
    trashed = os.listdir(get_settings().TRASH_DIR)
    assert len(trashed) == 1 and trashed[0].endswith("_b.wav")  # ...e está na lixeira

    db = SessionLocal()
    try:
        assert db.get(models.Track, dup_id).is_deleted is True
        item = db.query(models.TrashedItem).filter_by(track_id=dup_id).one()
        assert item.acao == "trashed" and item.caminho_original.endswith("b.wav")
    finally:
        db.close()
    assert groups() == []
    assert client.get(f"/api/stream/{dup_id}").status_code == 404
    # rescan não traz a faixa de volta
    scan(music_dir)
    titles = [t["caminho_arquivo"] for t in client.get("/api/tracks").json()]
    assert not any(p.endswith("b.wav") for p in titles)


def test_resolve_invert_trashes_recommended_and_repoints_others(music_dir):
    write_wav(f"{music_dir}/a.wav", 100)
    write_wav(f"{music_dir}/b.wav", 100)
    write_wav(f"{music_dir}/c.wav", 100)
    scan(music_dir)
    (g,) = groups()
    orig_id = g["original"]["id"]
    dup1, dup2 = [d["id"] for d in g["duplicates"]]

    res = client.post(f"/api/duplicates/{dup1}/resolve", json={"action": "invert"})
    assert res.status_code == 200
    assert res.json()["kept_track_id"] == dup1 and res.json()["trashed_track_id"] == orig_id
    assert not os.path.exists(f"{music_dir}/a.wav")

    (g,) = groups()  # sobrou um grupo: dup1 é a principal e dup2 aponta para ela
    assert g["original"]["id"] == dup1
    assert [d["id"] for d in g["duplicates"]] == [dup2]


def test_resolve_ignore_keeps_both_and_survives_redetect(music_dir):
    three_files(music_dir)
    scan(music_dir)
    _, dup_id = _ids(music_dir)

    res = client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "ignore"})
    assert res.status_code == 200
    assert os.path.exists(f"{music_dir}/a.wav") and os.path.exists(f"{music_dir}/b.wav")
    assert groups() == []

    assert client.post("/api/duplicates/detect").status_code == 202
    st = wait_job()
    assert st["kind"] == "detect" and st["state"] == "completed"
    assert groups() == []  # falso positivo não volta
    # resolver de novo não faz sentido
    assert client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "keep"}).status_code == 409


def test_resolve_errors(music_dir):
    assert client.post("/api/duplicates/999999/resolve", json={"action": "keep"}).status_code == 404
    three_files(music_dir)
    scan(music_dir)
    _, dup_id = _ids(music_dir)
    assert client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "apagar"}).status_code == 422

    os.remove(f"{music_dir}/b.wav")  # arquivo sumiu fora do app
    res = client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "keep"})
    assert res.status_code == 409
    db = SessionLocal()
    try:  # nada foi alterado no banco
        t = db.get(models.Track, dup_id)
        assert t.is_deleted is False and t.is_duplicate_resolved is False
        assert db.query(models.TrashedItem).count() == 0
    finally:
        db.close()


def test_trash_inside_library_is_not_indexed(music_dir, monkeypatch):
    monkeypatch.setattr(get_settings(), "TRASH_DIR", f"{music_dir}/.trash")
    three_files(music_dir)
    scan(music_dir)
    _, dup_id = _ids(music_dir)
    client.post(f"/api/duplicates/{dup_id}/resolve", json={"action": "keep"})
    assert os.listdir(f"{music_dir}/.trash")
    st = scan(music_dir)
    assert st["scanned"] == 2  # a.wav e c.wav; o arquivo da lixeira fica de fora


def test_fingerprint_prefilter_keeps_copies_and_drops_unrelated():
    import random

    rnd = random.Random(7)
    a = [rnd.getrandbits(32) for _ in range(300)]
    # cópia com ruído (alguns bits trocados) e deslocada em 5 quadros
    noisy = [x ^ (1 << rnd.randrange(32)) if rnd.random() < 0.5 else x for x in a]
    shifted = [0] * 5 + noisy
    other = [rnd.getrandbits(32) for _ in range(300)]
    assert fp.might_match(a, a)
    assert fp.might_match(a, shifted)
    assert not fp.might_match(a, other)
    assert fp.might_match(a[:40], other[:40])  # curto demais: não decide, deixa o completo comparar
