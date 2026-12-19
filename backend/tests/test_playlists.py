import uuid

from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services.scanner import apply_meta

client = TestClient(app)


def _track(titulo: str, dur=100.0) -> int:
    db = SessionLocal()
    try:
        t = models.Track(caminho_arquivo=f"pl/{uuid.uuid4().hex}.mp3", is_deleted=False)
        apply_meta(db, t, {
            "titulo": titulo, "artista": "Banda", "album": "Disco", "album_artista": None,
            "numero_faixa": None, "genero": None, "ano": None, "formato": "mp3",
            "duracao_segundos": dur, "bitrate": 128, "tamanho_bytes": 1, "mtime": 1.0,
        })
        db.add(t)
        db.commit()
        return t.id
    finally:
        db.close()


def _set_deleted(track_id: int, value: bool):
    db = SessionLocal()
    try:
        db.get(models.Track, track_id).is_deleted = value
        db.commit()
    finally:
        db.close()


def _new(tag=None):
    nome = f"Lista {tag or uuid.uuid4().hex[:8]}"
    r = client.post("/api/playlists", json={"nome": nome})
    assert r.status_code == 201, r.text
    return r.json()


def _titles(pid):
    return [i["track"]["titulo"] for i in client.get(f"/api/playlists/{pid}").json()["itens"]]


def test_create_list_rename_delete_and_unique_name():
    pl = _new()
    assert pl["total_faixas"] == 0 and pl["duracao_total"] == 0
    dup = client.post("/api/playlists", json={"nome": pl["nome"].upper().replace("LISTA", "  lista ")})
    assert dup.status_code == 409
    assert pl["id"] in [p["id"] for p in client.get("/api/playlists").json()]

    novo = f"Renomeada {uuid.uuid4().hex[:6]}"
    r = client.patch(f"/api/playlists/{pl['id']}", json={"nome": novo, "descricao": "  rock  "})
    assert r.status_code == 200 and r.json()["nome"] == novo and r.json()["descricao"] == "rock"
    other = _new()
    assert client.patch(f"/api/playlists/{other['id']}", json={"nome": novo}).status_code == 409
    assert client.patch(f"/api/playlists/{pl['id']}", json={"nome": novo}).status_code == 200  # o próprio nome

    assert client.delete(f"/api/playlists/{pl['id']}").status_code == 204
    assert client.get(f"/api/playlists/{pl['id']}").status_code == 404
    assert client.post("/api/playlists", json={"nome": "   "}).status_code == 422


def test_add_keeps_order_skips_duplicates_and_invalid_ids():
    tag = uuid.uuid4().hex[:6]
    a, b, c = (_track(f"{n}-{tag}", dur=60) for n in "ABC")
    pl = _new()
    r = client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [c, a, 999999, c]})
    assert r.json() == {"added": 2, "skipped": 2}
    assert _titles(pl["id"]) == [f"C-{tag}", f"A-{tag}"]
    r = client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [a, b]})
    assert r.json() == {"added": 1, "skipped": 1}
    assert _titles(pl["id"]) == [f"C-{tag}", f"A-{tag}", f"B-{tag}"]
    # duplicatas permitidas quando pedido
    r = client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [a], "skip_existing": False})
    assert r.json()["added"] == 1 and len(_titles(pl["id"])) == 4
    s = next(p for p in client.get("/api/playlists").json() if p["id"] == pl["id"])
    assert s["total_faixas"] == 4 and s["duracao_total"] == 240 and s["tamanho_total"] == 4  # 4 entradas de 1 byte


def test_remove_and_reorder():
    tag = uuid.uuid4().hex[:6]
    ids = [_track(f"{n}-{tag}") for n in "ABCD"]
    pl = _new()
    client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": ids})
    itens = client.get(f"/api/playlists/{pl['id']}").json()["itens"]
    assert [i["posicao"] for i in itens] == [0, 1, 2, 3]

    assert client.delete(f"/api/playlists/{pl['id']}/entries/{itens[1]['entry_id']}").status_code == 204
    itens = client.get(f"/api/playlists/{pl['id']}").json()["itens"]
    assert [i["track"]["titulo"] for i in itens] == [f"A-{tag}", f"C-{tag}", f"D-{tag}"]
    assert [i["posicao"] for i in itens] == [0, 1, 2]  # renumerado

    new_order = [itens[2]["entry_id"], itens[0]["entry_id"], itens[1]["entry_id"]]
    assert client.put(f"/api/playlists/{pl['id']}/order", json={"entry_ids": new_order}).status_code == 204
    assert _titles(pl["id"]) == [f"D-{tag}", f"A-{tag}", f"C-{tag}"]

    # ordem inválida: faltando, repetida ou com entrada de fora
    assert client.put(f"/api/playlists/{pl['id']}/order", json={"entry_ids": new_order[:2]}).status_code == 400
    assert client.put(f"/api/playlists/{pl['id']}/order", json={"entry_ids": new_order + new_order[:1]}).status_code == 400
    assert client.delete(f"/api/playlists/{pl['id']}/entries/999999").status_code == 404


def test_trashed_tracks_are_hidden_and_come_back_on_restore():
    tag = uuid.uuid4().hex[:6]
    a, b = _track(f"A-{tag}", dur=30), _track(f"B-{tag}", dur=30)
    pl = _new()
    client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [a, b]})
    _set_deleted(a, True)
    assert _titles(pl["id"]) == [f"B-{tag}"]
    s = next(p for p in client.get("/api/playlists").json() if p["id"] == pl["id"])
    assert s["total_faixas"] == 1 and s["duracao_total"] == 30
    # não dá para reordenar escondendo a faixa: a ordem refere-se só às visíveis
    only = client.get(f"/api/playlists/{pl['id']}").json()["itens"][0]["entry_id"]
    assert client.put(f"/api/playlists/{pl['id']}/order", json={"entry_ids": [only]}).status_code == 204
    # faixa na lixeira nem entra numa playlist
    assert client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [a]}).json()["added"] == 0
    _set_deleted(a, False)
    assert _titles(pl["id"]) == [f"B-{tag}", f"A-{tag}"]  # voltou, depois das visíveis


def test_deleting_playlist_keeps_tracks_and_actions_are_audited():
    tag = uuid.uuid4().hex[:6]
    t = _track(f"Fica-{tag}")
    pl = _new(tag)
    client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [t]})
    client.delete(f"/api/playlists/{pl['id']}")
    assert client.get("/api/tracks", params={"q": f"fica-{tag}"}).json()[0]["id"] == t

    items = client.get("/api/audit", params={"q": tag, "limit": 50}).json()["items"]
    got = {i["action"] for i in items}
    assert {"playlist_created", "playlist_tracks_added", "playlist_deleted"} <= got


def test_changes_require_login_when_protected(monkeypatch):
    pl = _new()
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED_FOR_CHANGES", True)
    assert client.post("/api/playlists", json={"nome": "x"}).status_code == 401
    assert client.patch(f"/api/playlists/{pl['id']}", json={"nome": "y"}).status_code == 401
    assert client.delete(f"/api/playlists/{pl['id']}").status_code == 401
    assert client.post(f"/api/playlists/{pl['id']}/tracks", json={"track_ids": [1]}).status_code == 401
    assert client.put(f"/api/playlists/{pl['id']}/order", json={"entry_ids": []}).status_code == 401
    assert client.get("/api/playlists").status_code == 200  # leitura continua aberta
