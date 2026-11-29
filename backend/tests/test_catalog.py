import tempfile

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.media import make_audio, needs_ffmpeg
from tests.test_trash import scan

pytestmark = [pytest.mark.usefixtures("clean_db"), needs_ffmpeg]
client = TestClient(app)


@pytest.fixture
def lib():
    with tempfile.TemporaryDirectory() as d:
        make_audio(f"{d}/a1.mp3", title="Hey Jude", artist="The Beatles", album="Past Masters", genre="Rock", date="1968")
        make_audio(f"{d}/a2.mp3", title="Let It Be", artist="The Beatles", album="Let It Be", genre="Rock", date="1970")
        make_audio(f"{d}/b1.flac", title="Halo", artist="Beyoncé", album="I Am", genre="Pop", date="2008")
        make_audio(f"{d}/b2.flac", title="Sweet Dreams", artist="Beyoncé", album="I Am", genre="Pop", date="2008")
        scan(d)
        yield d


def titles(**params):
    r = client.get("/api/tracks", params=params)
    assert r.status_code == 200
    return [t["titulo"] for t in r.json()], int(r.headers["X-Total-Count"])


def test_tracks_filters_sort_and_total(lib):
    assert titles()[1] == 4
    names, total = titles(genero="rock")
    assert sorted(names) == ["Hey Jude", "Let It Be"] and total == 2
    assert titles(formato="FLAC")[1] == 2
    assert titles(ano=1970)[0] == ["Let It Be"]
    names, total = titles(limit=1, skip=1)
    assert len(names) == 1 and total == 4
    assert titles(sort="titulo")[0] == ["Halo", "Hey Jude", "Let It Be", "Sweet Dreams"]
    assert titles(sort="titulo", order="desc")[0][0] == "Sweet Dreams"
    assert titles(sort="ano", order="desc")[0][-1] == "Hey Jude"
    # busca sem acento também informa o total correto, antes da paginação
    names, total = titles(q="beyonce", limit=1)
    assert len(names) == 1 and total == 2
    assert client.get("/api/tracks", params={"sort": "x"}).status_code == 422


def test_artists(lib):
    r = client.get("/api/artists")
    got = {a["nome"]: a for a in r.json()}
    assert r.headers["X-Total-Count"] == "2"
    assert got["The Beatles"]["total_albuns"] == 2 and got["The Beatles"]["total_faixas"] == 2
    assert got["Beyoncé"]["total_albuns"] == 1 and got["Beyoncé"]["total_faixas"] == 2
    assert [a["nome"] for a in client.get("/api/artists", params={"q": "beyonce"}).json()] == ["Beyoncé"]
    assert client.get("/api/artists", params={"sort": "faixas"}).json()[0]["nome"] == "Beyoncé"


def test_albums_and_artist_filter(lib):
    albums = client.get("/api/albums").json()
    assert {a["titulo"] for a in albums} == {"Past Masters", "Let It Be", "I Am"}
    iam = next(a for a in albums if a["titulo"] == "I Am")
    assert iam["total_faixas"] == 2 and iam["artista_nome"] and iam["duracao_total"] > 3
    beatles = next(a for a in client.get("/api/artists").json() if a["nome"] == "The Beatles")
    r = client.get("/api/albums", params={"artista_id": beatles["id"]})
    assert {a["titulo"] for a in r.json()} == {"Past Masters", "Let It Be"}
    assert r.headers["X-Total-Count"] == "2"
    assert [a["titulo"] for a in client.get("/api/albums", params={"q": "beyonce"}).json()] == ["I Am"]
    assert client.get("/api/albums", params={"sort": "ano"}).json()[0]["ano"] in (1968, None)


def test_hidden_tracks_do_not_count(lib):
    tid = client.get("/api/tracks", params={"q": "halo"}).json()[0]["id"]
    client.delete(f"/api/tracks/{tid}")
    assert next(a for a in client.get("/api/artists").json() if a["nome"] == "Beyoncé")["total_faixas"] == 1
    st = client.get("/api/stats").json()
    assert st["total_faixas"] == 3 and st["itens_lixeira"] == 1


def test_stats(lib):
    st = client.get("/api/stats").json()
    assert st["total_faixas"] == 4 and st["total_artistas"] == 2 and st["total_albuns"] == 3
    assert st["duracao_total"] > 6 and st["tamanho_total"] > 0
    assert {f["valor"]: f["total"] for f in st["formatos"]} == {"mp3": 2, "flac": 2}
    assert {g["valor"]: g["total"] for g in st["generos"]} == {"Rock": 2, "Pop": 2}
    assert [a["valor"] for a in st["anos"]] == ["2008", "1970", "1968"]
    assert st["grupos_duplicatas"] == 0


def test_tracks_by_ids(lib):
    all_ = client.get("/api/tracks").json()
    pick = [all_[3]["id"], all_[0]["id"]]
    r = client.get("/api/tracks", params={"ids": ",".join(map(str, pick)) + ",999999"})
    assert {t["id"] for t in r.json()} == set(pick)  # id inexistente é simplesmente ignorado
    assert r.headers["X-Total-Count"] == "2"
    # faixa na lixeira não volta (a fila restaurada não deve mostrar o que sumiu)
    client.delete(f"/api/tracks/{pick[0]}")
    assert [t["id"] for t in client.get("/api/tracks", params={"ids": str(pick[0])}).json()] == []
    assert client.get("/api/tracks", params={"ids": "1,x"}).status_code == 422
    assert client.get("/api/tracks", params={"ids": ",".join(["1"] * 201)}).status_code == 422
    assert client.get("/api/tracks", params={"ids": ""}).json() == []
