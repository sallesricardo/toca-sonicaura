"""Exportar playlist para uma pasta: nomes, ordem, .m3u8, pular o que já existe, espaço, cancelar e segurança."""
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services import playlist_export
from app.services.auth import hash_password
from app.services.scanner import apply_meta

client = TestClient(app)
PW = "senha-forte-123"
ROOT = os.path.abspath(os.environ["EXPORT_DIR"])


@pytest.fixture(autouse=True)
def _inline(monkeypatch):
    playlist_export.clear()
    monkeypatch.setattr(playlist_export, "_spawn", lambda fn, *a: fn(*a))  # copia na hora, sem thread
    yield
    playlist_export.clear()


def _src_dir():
    d = os.path.join(os.path.dirname(ROOT), "src")
    os.makedirs(d, exist_ok=True)
    return d


def _track(titulo, artista="Banda", content=b"x" * 10, ext="mp3", dur=60.0, create_file=True) -> int:
    path = os.path.join(_src_dir(), f"{uuid.uuid4().hex}.{ext}")
    if create_file:
        with open(path, "wb") as fh:
            fh.write(content)
    db = SessionLocal()
    try:
        t = models.Track(caminho_arquivo=path, is_deleted=False)
        apply_meta(db, t, {
            "titulo": titulo, "artista": artista, "album": "Disco", "album_artista": None,
            "numero_faixa": None, "genero": None, "ano": None, "formato": ext,
            "duracao_segundos": dur, "bitrate": 128, "tamanho_bytes": len(content), "mtime": 1.0,
        })
        db.add(t)
        db.commit()
        return t.id
    finally:
        db.close()


def _playlist(track_ids):
    pl = client.post("/api/playlists", json={"nome": f"Viagem {uuid.uuid4().hex[:6]}"}).json()
    client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": track_ids})
    return pl


def _export(pl, **body):
    return client.post(f"/api/playlists/{pl['id']}/export", json=body)


def _files(path):
    return sorted(os.listdir(path))


def test_exports_in_playlist_order_with_numbers_and_m3u():
    tag = uuid.uuid4().hex[:6]
    a = _track(f"Alfa {tag}", content=b"AAAA", dur=100)
    b = _track(f"Beta {tag}", artista="Outra", content=b"BBBBBB", ext="flac", dur=200.4)
    pl = _playlist([b, a])  # a ordem da playlist manda, não a do alfabeto
    r = _export(pl, subpasta=f"pen-{tag}")
    assert r.status_code == 202, r.text
    job = client.get(f"/api/playlists/exports/{r.json()['id']}").json()
    dest = os.path.join(ROOT, f"pen-{tag}")
    assert job["state"] == "completed" and job["copiadas"] == 2 and job["ignoradas"] == 0 and job["erros"] == []
    assert job["total"] == 2 and job["processed"] == 2 and job["bytes_copiados"] == 10 and job["destino"] == dest
    assert _files(dest) == [f"01 - Outra - Beta {tag}.flac", f"02 - Banda - Alfa {tag}.mp3", job["m3u"]]
    with open(os.path.join(dest, f"01 - Outra - Beta {tag}.flac"), "rb") as fh:
        assert fh.read() == b"BBBBBB"
    m3u = open(os.path.join(dest, job["m3u"]), encoding="utf-8").read().splitlines()
    assert m3u == ["#EXTM3U", f"#EXTINF:200,Outra - Beta {tag}", f"01 - Outra - Beta {tag}.flac",
                   f"#EXTINF:100,Banda - Alfa {tag}", f"02 - Banda - Alfa {tag}.mp3"]
    assert not [f for f in _files(dest) if f.endswith(".part")]


def test_default_folder_is_the_playlist_name_and_options_can_be_off():
    tag = uuid.uuid4().hex[:6]
    pl = _playlist([_track(f"Solo {tag}"), _track(f"Solo {tag}")])  # mesmo título: sem número, colide
    job = _export(pl, numerar=False, m3u=False).json()
    dest = os.path.join(ROOT, pl["nome"])
    assert job["destino"] == dest and job["m3u"] is None
    assert _files(dest) == [f"Banda - Solo {tag} (2).mp3", f"Banda - Solo {tag}.mp3"]


def test_names_are_safe_for_fat_and_nested_folders_work():
    tag = uuid.uuid4().hex[:6]
    t = _track(f'A/B: "Quem?" * <{tag}>|', artista="AC/DC")
    pl = _playlist([t])
    job = _export(pl, subpasta=f"Rock/{tag}", m3u=False).json()
    dest = os.path.join(ROOT, "Rock", tag)
    assert job["destino"] == dest
    (name,) = _files(dest)
    assert not set('/\\:*?"<>|') & set(name) and name.startswith("01 - AC_DC - ") and name.endswith(".mp3")


def test_second_run_skips_what_is_already_there_and_completes_the_rest():
    tag = uuid.uuid4().hex[:6]
    pl = _playlist([_track(f"Um {tag}"), _track(f"Dois {tag}")])
    first = _export(pl, subpasta=f"re-{tag}", m3u=False).json()
    dest = first["destino"]
    again = _export(pl, subpasta=f"re-{tag}", m3u=False).json()
    assert (again["copiadas"], again["ignoradas"]) == (0, 2)
    os.remove(os.path.join(dest, f"02 - Banda - Dois {tag}.mp3"))
    third = _export(pl, subpasta=f"re-{tag}", m3u=False).json()
    assert (third["copiadas"], third["ignoradas"]) == (1, 1) and len(_files(dest)) == 2
    # arquivo de outra pessoa na pasta fica como está
    open(os.path.join(dest, "foto.jpg"), "wb").close()
    _export(pl, subpasta=f"re-{tag}", m3u=False)
    assert "foto.jpg" in _files(dest)


def test_missing_source_is_reported_and_left_out_of_the_m3u():
    tag = uuid.uuid4().hex[:6]
    ok, gone = _track(f"Existe {tag}"), _track(f"Sumiu {tag}", create_file=False)
    job = _export(_playlist([gone, ok]), subpasta=f"fa-{tag}").json()
    assert job["state"] == "completed" and job["copiadas"] == 1 and len(job["erros"]) == 1 and "Sumiu" in job["erros"][0]
    m3u = open(os.path.join(job["destino"], job["m3u"]), encoding="utf-8").read()
    assert "Existe" in m3u and "Sumiu" not in m3u


@pytest.mark.parametrize("sub", ["../fora", "/etc", "a/../../b", "..", ".", "  /  "])
def test_destination_cannot_escape_the_export_root(sub):
    pl = _playlist([_track("Qualquer")])
    assert _export(pl, subpasta=sub).status_code == 422
    assert not os.path.exists(os.path.join(os.path.dirname(ROOT), "fora"))


def test_not_enough_space_is_refused_before_copying(monkeypatch):
    tag = uuid.uuid4().hex[:6]
    pl = _playlist([_track(f"Grande {tag}", content=b"x" * 5000)])
    real = playlist_export.shutil.disk_usage
    monkeypatch.setattr(playlist_export.shutil, "disk_usage", lambda p: real(p)._replace(free=100))
    r = _export(pl, subpasta=f"cheio-{tag}")
    assert r.status_code == 409 and "Espaço insuficiente" in r.json()["detail"]
    assert os.listdir(os.path.join(ROOT, f"cheio-{tag}")) == []


def test_only_one_export_at_a_time_and_cancel(monkeypatch):
    tag = uuid.uuid4().hex[:6]
    pl = _playlist([_track(f"X {tag}"), _track(f"Y {tag}")])
    started = []
    monkeypatch.setattr(playlist_export, "_spawn", lambda fn, *a: started.append((fn, a)))  # fica "running"
    job = _export(pl, subpasta=f"c1-{tag}").json()
    assert job["state"] == "running"
    other = _export(pl, subpasta=f"c2-{tag}")
    assert other.status_code == 409 and "andamento" in other.json()["detail"]
    assert client.post(f"/api/playlists/exports/{job['id']}/cancel").status_code == 204
    fn, args = started[0]
    fn(*args)  # a thread acordaria agora: vê o cancelamento antes da primeira cópia
    done = client.get(f"/api/playlists/exports/{job['id']}").json()
    assert done["state"] == "cancelled" and done["copiadas"] == 0 and done["finished_at"] is not None
    assert _export(pl, subpasta=f"c3-{tag}").status_code == 202  # liberou


def test_validation_errors_and_unknown_ids():
    empty = client.post("/api/playlists", json={"nome": f"Vazia {uuid.uuid4().hex[:6]}"}).json()
    assert _export(empty).status_code == 422
    assert client.post("/api/playlists/999999/export", json={}).status_code == 404
    assert client.get("/api/playlists/exports/nao-existe").status_code == 404
    assert client.post("/api/playlists/exports/nao-existe/cancel").status_code == 404
    pl = _playlist([_track("Qualquer")])
    assert _export(pl, extra=1).status_code == 422


def test_export_info_and_audit():
    tag = uuid.uuid4().hex[:6]
    pl = _playlist([_track(f"Info {tag}")])
    _export(pl, subpasta=f"info-{tag}")
    info = client.get("/api/playlists/export-info").json()
    assert info["raiz"] == ROOT and info["existe"] is True and info["livre_bytes"] > 0 and f"info-{tag}" in info["subpastas"]
    items = client.get("/api/audit", params={"action": "playlist_exported", "limit": 50}).json()["items"]
    assert any(i["target"] == pl["nome"] and i["detail"]["faixas"] == 1 for i in items)


def test_playlist_totals_include_size():
    a, b = _track("T1", content=b"x" * 1000), _track("T2", content=b"x" * 2500)
    pl = _playlist([a, b])
    s = next(p for p in client.get("/api/playlists").json() if p["id"] == pl["id"])
    assert s["tamanho_total"] == 3500
    assert client.get(f"/api/playlists/{pl['id']}").json()["tamanho_total"] == 3500


# ---------- permissões ----------

def _user(role="user"):
    name = f"exp_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=hash_password(PW), is_active=True, role=role))
        db.commit()
    finally:
        db.close()
    token = client.post("/api/auth/login", json={"username": name, "password": PW}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_only_library_managers_export(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED", True)
    admin, user = _user("admin"), _user()
    pl = client.post("/api/playlists", json={"nome": f"Perm {uuid.uuid4().hex[:6]}"}, headers=user).json()
    client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [_track("Perm")]}, headers=user)
    assert client.get("/api/playlists/export-info", headers=user).status_code == 403
    assert client.post(f"/api/playlists/{pl['id']}/export", json={}, headers=user).status_code == 403
    assert client.post("/api/playlists/exports/x/cancel", headers=user).status_code == 403
    assert client.get("/api/playlists/exports/x", headers=user).status_code == 403
    assert client.get("/api/playlists/export-info").status_code == 401
    job = client.post(f"/api/playlists/{pl['id']}/export", json={}, headers=admin)
    assert job.status_code == 202 and client.get(f"/api/playlists/exports/{job.json()['id']}", headers=admin).status_code == 200
