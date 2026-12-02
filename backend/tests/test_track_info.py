import os
import tempfile
import wave

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services.scanner import apply_meta
from tests.test_users import admin, make_user  # noqa: F401

client = TestClient(app)


def _wav(path: str) -> None:
    with wave.open(path, "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\x00\x00" * 8000)


def _track(path: str, size=None, mtime=None) -> int:
    db = SessionLocal()
    try:
        t = models.Track(caminho_arquivo=path, is_deleted=False)
        apply_meta(db, t, {
            "titulo": "Informada", "artista": "Banda Info", "album": "Disco Info", "album_artista": None,
            "numero_faixa": 3, "genero": "Rock", "ano": 2001, "formato": "wav",
            "duracao_segundos": 1.0, "bitrate": 128, "tamanho_bytes": size, "mtime": mtime,
        })
        t.file_hash = "abc123"
        db.add(t)
        db.commit()
        return t.id
    finally:
        db.close()


def test_info_combines_database_disk_and_usage(admin):
    path = os.path.join(tempfile.mkdtemp(prefix="info-"), "faixa.wav")
    _wav(path)
    st = os.stat(path)
    tid = _track(path, st.st_size, st.st_mtime)
    db = SessionLocal()
    try:
        pl = models.Playlist(nome="Minha", nome_normalizado=f"minha-{tid}")
        db.add(pl)
        db.flush()
        db.add(models.PlaylistTrack(playlist_id=pl.id, track_id=tid, posicao=0))
        db.add(models.Favorite(user_id=admin["id"], track_id=tid))
        db.commit()
    finally:
        db.close()
    db = SessionLocal()
    try:
        db.add(models.TrackPlay(user_id=admin["id"], track_id=tid))
        db.commit()
    finally:
        db.close()

    info = client.get(f"/api/tracks/{tid}/info", headers=admin["headers"]).json()
    assert info["etiquetas"] == {"titulo": "Informada", "artista": "Banda Info", "album": "Disco Info",
                                 "artista_do_album": "Banda Info", "numero_faixa": 3, "genero": "Rock", "ano": 2001}
    assert info["arquivo"]["nome"] == "faixa.wav" and info["arquivo"]["formato"] == "wav"
    assert info["disco"]["existe"] and info["disco"]["tamanho_bytes"] == st.st_size
    assert info["disco"]["mudou_desde_o_scan"] is False
    assert info["disco"]["taxa_amostragem_hz"] == 8000 and info["disco"]["canais"] == 1
    assert info["identificacao"]["hash_completo"] == "abc123"
    assert info["uso"]["favorita"] is True and [p["nome"] for p in info["uso"]["playlists"]] == ["Minha"]
    assert info["uso"]["reproducoes"]["total"] == 1 and info["uso"]["reproducoes"]["ultima"]
    assert info["capa"]["tem_capa"] is False and info["estado"]["arquivo_ausente"] is False


def test_info_flags_changed_and_missing_files():
    path = os.path.join(tempfile.mkdtemp(prefix="info-"), "x.wav")
    _wav(path)
    tid = _track(path, 1, 1.0)  # valores do scan não batem com o disco
    assert client.get(f"/api/tracks/{tid}/info").json()["disco"]["mudou_desde_o_scan"] is True
    gone = _track(path + ".sumiu", 1, 1.0)
    d = client.get(f"/api/tracks/{gone}/info").json()["disco"]
    assert d["existe"] is False and d["tamanho_bytes"] is None
    assert client.get("/api/tracks/99999999/info").status_code == 404


def test_play_start_records_a_row_and_counts_are_scoped(admin):
    import uuid
    path = os.path.join(tempfile.mkdtemp(prefix="info-"), "p.wav")
    _wav(path)
    tid = _track(path, 1, 1.0)
    other = make_user("user", prefix="outro")
    beat = {"device_id": "device-aaaa1", "device_name": "x", "track_id": tid, "play_id": uuid.uuid4().hex,
            "playing": True, "position": 0, "duration": 1}
    assert client.put("/api/now-playing", json=beat, headers=admin["headers"]).status_code == 204
    beat2 = {**beat, "play_id": uuid.uuid4().hex, "device_id": "device-bbbb2"}
    assert client.put("/api/now-playing", json=beat2, headers=other["headers"]).status_code == 204
    # o mesmo play_id de novo (batimento) não conta outra vez
    assert client.put("/api/now-playing", json=beat2, headers=other["headers"]).status_code == 204

    def total(h):
        return client.get(f"/api/tracks/{tid}/info", headers=h).json()["uso"]["reproducoes"]["total"]

    assert total(admin["headers"]) == 2  # modo sem proteção nos testes: todos
    db = SessionLocal()
    try:
        assert db.query(models.TrackPlay).filter_by(track_id=tid).count() == 2
        # excluir o usuário apaga as reproduções dele
        client.delete(f"/api/users/{other['id']}", headers=admin["headers"])
        assert db.query(models.TrackPlay).filter_by(track_id=tid).count() == 1
    finally:
        db.close()


def test_info_resolves_relative_paths_against_music_dir(monkeypatch):
    """O scan guarda o caminho relativo a MUSIC_DIR: o disco tem de ser checado no caminho completo."""
    from app.config import get_settings

    music = tempfile.mkdtemp(prefix="info-rel-")
    monkeypatch.setattr(get_settings(), "MUSIC_DIR", music)
    os.makedirs(os.path.join(music, "Banda"))
    path = os.path.join(music, "Banda", "rel.wav")
    _wav(path)
    st = os.stat(path)
    tid = _track(os.path.join("Banda", "rel.wav"), st.st_size, st.st_mtime)
    info = client.get(f"/api/tracks/{tid}/info").json()
    assert info["arquivo"]["caminho"] == os.path.join("Banda", "rel.wav")
    assert info["arquivo"]["caminho_completo"] == os.path.abspath(path)
    assert info["disco"]["existe"] is True and info["disco"]["mudou_desde_o_scan"] is False
    assert info["disco"]["taxa_amostragem_hz"]
