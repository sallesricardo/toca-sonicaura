import os
import wave
import tempfile
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def wait_scan(timeout: float = 15.0) -> dict:
    """Espera o scan em background terminar e devolve o status final."""
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get("/api/scan/status").json()
        if status["state"] != "running":
            return status
        time.sleep(0.05)
    raise AssertionError("scan não terminou a tempo")


def write_wav(path: str, seconds: float = 1.0, value: int = 0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(value.to_bytes(2, "little", signed=True) * int(8000 * seconds))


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


def test_scan_and_stream_with_range():
    import uuid
    unique_id = uuid.uuid4().hex[:6]
    expected_title = f"Faixa Teste {unique_id}"

    # Cria diretório temporário simulando MUSIC_DIR
    with tempfile.TemporaryDirectory() as temp_dir:
        # Cria arquivo WAV válido (1 segundo de silêncio)
        track_filename = f"01 - {expected_title}.wav"
        file_path = os.path.join(temp_dir, track_filename)
        with wave.open(file_path, "w") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(44100)
            f.writeframes(b"\x00\x00" * 44100)

        file_size = os.path.getsize(file_path)
        assert file_size > 0

        # Dispara scan apontando para o diretório temporário
        scan_res = client.post("/api/scan", json={"music_dir": temp_dir})
        assert scan_res.status_code == 202
        scan_data = wait_scan()
        assert scan_data["state"] == "completed"
        assert scan_data["scanned"] == 1
        assert scan_data["added"] == 1
        assert scan_data["error_count"] == 0

        # Lista as faixas para pegar o track_id criado
        tracks_res = client.get("/api/tracks")
        assert tracks_res.status_code == 200
        tracks = tracks_res.json()
        matching = [t for t in tracks if t["titulo"] == expected_title]
        assert len(matching) == 1
        scanned_track = matching[0]

        # Verifica dados extraídos / fallback
        assert scanned_track["formato"] == "wav"
        assert scanned_track["tamanho_bytes"] == file_size
        assert scanned_track["duracao_segundos"] == 1.0
        track_id = scanned_track["id"]

        # Testa streaming com requisição completa
        stream_res = client.get(f"/api/stream/{track_id}")
        assert stream_res.status_code == 200
        assert stream_res.headers["content-type"] == "audio/wav"
        assert len(stream_res.content) == file_size

        # Testa streaming com cabeçalho Range (Seek)
        range_res = client.get(
            f"/api/stream/{track_id}",
            headers={"Range": "bytes=0-99"},
        )
        assert range_res.status_code == 206
        assert range_res.headers.get("content-range") == f"bytes 0-99/{file_size}"
        assert len(range_res.content) == 100


def test_list_tracks_search_and_names():
    import uuid
    from app.database import SessionLocal
    from app import models

    tag = uuid.uuid4().hex[:8]
    db = SessionLocal()
    try:
        artista = models.Artist(nome=f"Banda {tag}", nome_normalizado=f"banda {tag}")
        db.add(artista)
        db.flush()
        album = models.Album(titulo=f"Disco {tag}", artista_id=artista.id)
        db.add(album)
        db.flush()
        db.add(
            models.Track(
                titulo=f"Musica {tag}",
                artista_id=artista.id,
                album_id=album.id,
                caminho_arquivo=f"x/{tag}.mp3",
            )
        )
        db.commit()
    finally:
        db.close()

    for termo in (f"musica {tag}", f"BANDA {tag}", f"disco {tag}"):
        res = client.get("/api/tracks", params={"q": termo})
        assert res.status_code == 200
        data = res.json()
        assert len(data) == 1, termo
        assert data[0]["artista_nome"] == f"Banda {tag}"
        assert data[0]["album_titulo"] == f"Disco {tag}"

    assert client.get("/api/tracks", params={"q": f"inexistente-{tag}"}).json() == []


def test_scan_status_idle_shape():
    status = client.get("/api/scan/status").json()
    assert status["state"] in {"idle", "running", "completed", "failed"}
    assert {"total", "processed", "added", "updated", "unchanged", "missing"} <= set(status)


def test_scan_unknown_dir_404():
    res = client.post("/api/scan", json={"music_dir": "/caminho/que/nao/existe"})
    assert res.status_code == 404


def test_scan_conflict_when_running():
    from app.services.scan_manager import scan_state

    wait_scan()
    assert scan_state.try_start("/tmp")  # simula scan em andamento
    try:
        with tempfile.TemporaryDirectory() as d:
            res = client.post("/api/scan", json={"music_dir": d})
            assert res.status_code == 409
    finally:
        scan_state.finish(None, None)


def test_incremental_scan_and_orphans():
    import time
    import uuid

    tag = uuid.uuid4().hex[:6]
    with tempfile.TemporaryDirectory() as d:
        a = os.path.join(d, f"01 - A {tag}.wav")
        b = os.path.join(d, f"02 - B {tag}.wav")
        write_wav(a)
        write_wav(b)

        def titles():
            return {t["titulo"] for t in client.get("/api/tracks", params={"q": tag}).json()}

        # 1º scan: tudo novo
        assert client.post("/api/scan", json={"music_dir": d}).status_code == 202
        st = wait_scan()
        assert (st["added"], st["updated"], st["unchanged"]) == (2, 0, 0)
        assert st["scanned"] == 2
        assert titles() == {f"A {tag}", f"B {tag}"}

        # 2º scan sem mudanças: tudo pulado
        client.post("/api/scan", json={"music_dir": d})
        st = wait_scan()
        assert (st["added"], st["updated"], st["unchanged"]) == (0, 0, 2)

        # arquivo alterado: só ele é reprocessado
        time.sleep(0.02)
        write_wav(a, seconds=2.0)
        client.post("/api/scan", json={"music_dir": d})
        st = wait_scan()
        assert (st["added"], st["updated"], st["unchanged"]) == (0, 1, 1)

        # arquivo removido fora do app: vira órfão e some da listagem
        os.remove(b)
        client.post("/api/scan", json={"music_dir": d})
        st = wait_scan()
        assert st["missing"] == 1
        assert titles() == {f"A {tag}"}

        # arquivo volta: é reativado
        write_wav(b)
        client.post("/api/scan", json={"music_dir": d})
        st = wait_scan()
        assert st["updated"] == 1 and st["missing"] == 0
        assert titles() == {f"A {tag}", f"B {tag}"}
