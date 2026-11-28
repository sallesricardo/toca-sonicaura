import pytest
from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app

pytestmark = pytest.mark.usefixtures("clean_db")

client = TestClient(app)


@pytest.fixture
def library():
    db = SessionLocal()
    try:
        def artist(nome, n_tracks, deleted=False, album=None):
            a = models.Artist(nome=nome, nome_normalizado=nome.lower())
            db.add(a)
            db.flush()
            alb = None
            if album:
                alb = models.Album(titulo=album, artista_id=a.id)
                db.add(alb)
                db.flush()
            for i in range(n_tracks):
                db.add(
                    models.Track(
                        titulo=f"{nome} {i}", artista_id=a.id, album_id=alb.id if alb else None,
                        caminho_arquivo=f"{nome}/{i}.mp3", is_deleted=deleted,
                    )
                )
            return a

        artist("Beyoncé", 3, album="Lemonade")
        artist("The Beatles", 5, album="Abbey Road")
        artist("Bee Gees", 1)
        artist("Artista Desconhecido", 2, album="Álbum Desconhecido")
        artist("Fantasma", 2, deleted=True, album="Álbum Fantasma")  # só faixas na lixeira
        db.commit()
    finally:
        db.close()


def get(q, **kw):
    res = client.get("/api/suggestions", params={"q": q, **kw})
    assert res.status_code == 200
    return res.json()


def test_accent_and_case_insensitive(library):
    assert [a["nome"] for a in get("BEYONCE")["artistas"]] == ["Beyoncé"]
    assert [a["nome"] for a in get("beyoncé")["artistas"]] == ["Beyoncé"]


def test_prefix_before_contains_and_ordering(library):
    names = [a["nome"] for a in get("be")["artistas"]]
    assert names[0] in {"Beyoncé", "Bee Gees"}  # prefixos vêm primeiro
    assert "The Beatles" in names  # contém "be"


def test_typo_tolerance(library):
    assert get("beatels")["artistas"][0]["nome"] == "The Beatles"
    assert get("abey road")["albuns"][0]["titulo"] == "Abbey Road"


def test_albums_include_artist_and_counts(library):
    (alb,) = get("lemonade")["albuns"]
    assert alb["artista_nome"] == "Beyoncé" and alb["total_faixas"] == 3


def test_excludes_unknown_placeholders_and_trashed(library):
    assert get("desconhecido") == {"artistas": [], "albuns": []}
    assert get("fantasma") == {"artistas": [], "albuns": []}


def test_tipo_and_limit_and_validation(library):
    r = get("be", tipo="artista")
    assert r["albuns"] == [] and r["artistas"]
    assert len(get("be", tipo="artista", limit=1)["artistas"]) == 1
    assert client.get("/api/suggestions", params={"q": ""}).status_code == 422
    assert client.get("/api/suggestions", params={"q": "x", "tipo": "musica"}).status_code == 422
