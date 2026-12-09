"""Podcasts: cadastro de feeds, só o último episódio baixa ao cadastrar, novos baixam sozinhos, retenção,
"já ouvi" por usuário, permissões e a proteção contra SSRF. A rede é falsa (httpx.MockTransport)."""
import io
import os
import uuid
import wave
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from app.services import podcasts, safe_http
from app.services.auth import hash_password

client = TestClient(app)
PW = "senha-forte-123"
NOW = datetime.now(timezone.utc)


def wav_bytes(seconds: float = 0.5) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * seconds))
    return buf.getvalue()


def feed_xml(title="Papo Reto", items=(), image=None):
    """items: (guid, título, datetime, url_do_áudio)"""
    body = "".join(
        f"<item><title>{t}</title><guid>{g}</guid><pubDate>{format_datetime(d)}</pubDate>"
        f'<enclosure url="{u}" type="audio/wav" length="1"/></item>'
        for g, t, d, u in items
    )
    img = f"<image><url>{image}</url></image>" if image else ""
    return (f'<?xml version="1.0"?><rss version="2.0"><channel><title>{title}</title>'
            f"<link>https://papo.test</link>{img}{body}</channel></rss>").encode()


class World:
    """Internet de mentira: url -> (status, headers, corpo)."""

    def __init__(self):
        self.pages = {}
        self.calls = []

    def serve(self, url, body=b"", status=200, headers=None):
        self.pages[url] = (status, headers or {}, body)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((str(request.url), dict(request.headers)))
        if str(request.url) not in self.pages:
            return httpx.Response(404)
        status, headers, body = self.pages[str(request.url)]
        if request.headers.get("if-none-match") and headers.get("etag") == request.headers["if-none-match"]:
            return httpx.Response(304)
        return httpx.Response(status, headers=headers, content=body)


@pytest.fixture
def world(monkeypatch, clean_db):
    w = World()
    monkeypatch.setattr(safe_http, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(w.handler), follow_redirects=False))
    monkeypatch.setattr(podcasts, "_submit", lambda fn, *a: fn(*a))  # downloads na hora, sem fila
    monkeypatch.setattr(get_settings(), "PODCASTS_ALLOW_PRIVATE_HOSTS", True)  # hosts de mentira não resolvem no DNS
    db = SessionLocal()
    try:
        db.query(models.EpisodeListen).delete()
        db.query(models.PodcastEpisode).delete()
        db.query(models.Podcast).delete()
        db.commit()
    finally:
        db.close()
    return w


def _feed(world, url, items, **kw):
    world.serve(url, feed_xml(items=items, **kw), headers={"content-type": "application/rss+xml"})
    for _g, _t, _d, audio in items:
        world.serve(audio, wav_bytes(), headers={"content-type": "audio/wav"})


def _three(world, url="https://papo.test/feed.xml"):
    items = [
        ("g3", "Episódio 3", NOW - timedelta(days=1), "https://papo.test/e3.wav"),
        ("g2", "Episódio 2", NOW - timedelta(days=8), "https://papo.test/e2.wav"),
        ("g1", "Episódio 1", NOW - timedelta(days=40), "https://papo.test/e1.wav"),
    ]
    _feed(world, url, items)
    return url


def _episodes(podcast_id):
    return {e["titulo"]: e for e in client.get(f"/api/podcasts/{podcast_id}/episodes").json()}


def test_add_downloads_only_the_latest_episode(world):
    r = client.post("/api/podcasts", json={"url": _three(world)})
    assert r.status_code == 201, r.text
    pod = r.json()
    assert pod["titulo"] == "Papo Reto" and pod["total_episodios"] == 3 and pod["baixados"] == 1 and pod["baixando"] == 0

    eps = _episodes(pod["id"])
    assert eps["Episódio 3"]["status"] == "baixado" and eps["Episódio 3"]["track"] is not None
    assert eps["Episódio 2"]["status"] == "disponivel" and eps["Episódio 1"]["status"] == "disponivel"
    assert eps["Episódio 2"]["track"] is None
    # ordem: do mais novo para o mais antigo
    assert [e["titulo"] for e in client.get(f"/api/podcasts/{pod['id']}/episodes").json()] == ["Episódio 3", "Episódio 2", "Episódio 1"]

    track = eps["Episódio 3"]["track"]
    assert track["genero"] == "Podcast" and track["artista_nome"] == "Papo Reto" and track["editavel"] is False
    assert os.path.isfile(track["caminho_arquivo"]) and track["caminho_arquivo"].startswith(podcasts.podcasts_dir())
    assert eps["Episódio 3"]["expira_em"] is not None
    # toca como qualquer faixa
    assert client.get(f"/api/stream/{track['id']}").status_code == 200


def test_episodes_stay_out_of_the_music_library(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    tid = _episodes(pod["id"])["Episódio 3"]["track"]["id"]

    assert client.get("/api/tracks").json() == []
    assert client.get("/api/artists").json() == [] and client.get("/api/albums").json() == []
    assert client.get("/api/stats").json()["total_faixas"] == 0
    assert client.post("/api/tracks/random", json={"count": 5}).json() == []
    assert client.get("/api/suggestions?q=papo").json() == {"artistas": [], "albuns": []}
    assert client.get("/api/admin/stats").json()["biblioteca"]["arquivos"] == 0
    # …mas a fila e as playlists buscam por id e enxergam o episódio
    assert [t["id"] for t in client.get(f"/api/tracks?ids={tid}").json()] == [tid]
    # e a lixeira não leva episódios
    assert client.delete(f"/api/tracks/{tid}").status_code == 409


def test_new_episodes_download_on_their_own_but_old_ones_do_not(world):
    url = _three(world)
    pod = client.post("/api/podcasts", json={"url": url}).json()
    items = [
        ("g5", "Episódio 5", NOW - timedelta(hours=2), "https://papo.test/e5.wav"),
        ("g4", "Episódio 4", NOW - timedelta(days=30), "https://papo.test/e4.wav"),  # mais velho que a retenção
        ("g3", "Episódio 3", NOW - timedelta(days=1), "https://papo.test/e3.wav"),
        ("g2", "Episódio 2", NOW - timedelta(days=8), "https://papo.test/e2.wav"),
        ("g1", "Episódio 1", NOW - timedelta(days=40), "https://papo.test/e1.wav"),
    ]
    _feed(world, url, items)
    r = client.post(f"/api/podcasts/{pod['id']}/check")
    assert r.status_code == 200 and r.json() == {"novos": 2, "erro": None}
    eps = _episodes(pod["id"])
    assert eps["Episódio 5"]["status"] == "baixado"
    assert eps["Episódio 4"]["status"] == "disponivel"  # seria apagado de imediato pela retenção
    # sem novidade: nada novo
    assert client.post(f"/api/podcasts/{pod['id']}/check").json()["novos"] == 0


def test_conditional_get_uses_etag(world):
    url = _three(world)
    world.serve(url, feed_xml(items=[("g3", "Episódio 3", NOW, "https://papo.test/e3.wav")]),
                headers={"etag": '"v1"', "content-type": "application/rss+xml"})
    world.serve("https://papo.test/e3.wav", wav_bytes(), headers={"content-type": "audio/wav"})
    pod = client.post("/api/podcasts", json={"url": url}).json()
    assert client.post(f"/api/podcasts/{pod['id']}/check").json() == {"novos": 0, "erro": None}
    assert world.calls[-1][1].get("if-none-match") == '"v1"'


def test_on_demand_download_of_an_older_episode(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    ep = _episodes(pod["id"])["Episódio 1"]
    r = client.post(f"/api/podcasts/episodes/{ep['id']}/download")
    assert r.status_code == 202
    again = _episodes(pod["id"])["Episódio 1"]
    assert again["status"] == "baixado" and again["track"]["titulo"] == "Episódio 1"
    # já baixado: pedir de novo não baixa outra vez
    calls = len(world.calls)
    client.post(f"/api/podcasts/episodes/{ep['id']}/download")
    assert len(world.calls) == calls


def test_failed_download_is_reported_and_can_be_retried(world):
    url = "https://papo.test/f.xml"
    world.serve(url, feed_xml(items=[("g1", "Quebrado", NOW, "https://papo.test/x.wav")]))
    world.serve("https://papo.test/x.wav", b"<html>nope</html>", headers={"content-type": "text/html"})
    pod = client.post("/api/podcasts", json={"url": url}).json()
    ep = _episodes(pod["id"])["Quebrado"]
    assert ep["status"] == "erro" and "áudio" in ep["erro"]
    assert [f for _r, _d, files in os.walk(podcasts.podcasts_dir()) for f in files if f.endswith(".part")] == []
    world.serve("https://papo.test/x.wav", wav_bytes(), headers={"content-type": "audio/wav"})
    client.post(f"/api/podcasts/episodes/{ep['id']}/download")
    assert _episodes(pod["id"])["Quebrado"]["status"] == "baixado"


def test_download_over_the_size_limit_fails_without_leftovers(world, monkeypatch):
    monkeypatch.setattr(get_settings(), "PODCASTS_MAX_EPISODE_MB", 0)  # qualquer arquivo passa do limite
    url = "https://papo.test/big.xml"
    world.serve(url, feed_xml(items=[("g1", "Grande", NOW, "https://papo.test/big.wav")]))
    world.serve("https://papo.test/big.wav", wav_bytes(), headers={"content-type": "audio/wav"})
    pod = client.post("/api/podcasts", json={"url": url}).json()
    assert _episodes(pod["id"])["Grande"]["status"] == "erro"
    leftovers = [f for _r, _d, files in os.walk(podcasts.podcasts_dir()) for f in files if "grande" in f.lower()]
    assert leftovers == []


def test_retention_removes_the_file_but_keeps_the_episode_and_it_can_come_back(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    ep = _episodes(pod["id"])["Episódio 3"]
    path, tid = ep["track"]["caminho_arquivo"], ep["track"]["id"]

    db = SessionLocal()
    try:
        db.get(models.PodcastEpisode, ep["id"]).baixado_em = NOW - timedelta(days=16)
        db.commit()
        assert podcasts.purge_expired(db) == 1
        assert podcasts.purge_expired(db) == 0
    finally:
        db.close()

    gone = _episodes(pod["id"])["Episódio 3"]
    assert gone["status"] == "removido" and gone["track"] is None and gone["expira_em"] is None
    assert not os.path.exists(path)
    assert client.get(f"/api/stream/{tid}").status_code == 404
    assert client.get(f"/api/podcasts/{pod['id']}").status_code in (404, 405)  # não há GET por id (a lista traz tudo)

    # baixar de novo reaproveita a mesma faixa (favoritos e playlists continuam valendo)
    client.post(f"/api/podcasts/episodes/{ep['id']}/download")
    back = _episodes(pod["id"])["Episódio 3"]
    assert back["status"] == "baixado" and back["track"]["id"] == tid and os.path.isfile(back["track"]["caminho_arquivo"])


def test_retention_zero_keeps_everything(world, monkeypatch):
    monkeypatch.setattr(get_settings(), "PODCASTS_RETENTION_DAYS", 0)
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    ep = _episodes(pod["id"])["Episódio 3"]
    assert ep["expira_em"] is None
    db = SessionLocal()
    try:
        db.get(models.PodcastEpisode, ep["id"]).baixado_em = NOW - timedelta(days=400)
        db.commit()
        assert podcasts.purge_expired(db) == 0
    finally:
        db.close()


def test_remove_podcast_deletes_files_and_hides_tracks(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    ep = _episodes(pod["id"])["Episódio 3"]
    path, tid = ep["track"]["caminho_arquivo"], ep["track"]["id"]
    assert client.delete(f"/api/podcasts/{pod['id']}").status_code == 204
    assert not os.path.exists(path)
    assert client.get("/api/podcasts").json() == []
    assert client.get(f"/api/stream/{tid}").status_code == 404
    assert client.get(f"/api/podcasts/{pod['id']}/episodes").status_code == 404


def test_duplicate_url_and_bad_feed(world):
    url = _three(world)
    assert client.post("/api/podcasts", json={"url": url}).status_code == 201
    assert client.post("/api/podcasts", json={"url": url}).status_code == 409
    world.serve("https://papo.test/pagina.html", b"<html><body>ola</body></html>")
    r = client.post("/api/podcasts", json={"url": "https://papo.test/pagina.html"})
    assert r.status_code == 422 and "feed" in r.json()["detail"].lower()
    world.serve("https://papo.test/vazio.xml", feed_xml(title="Sem áudio", items=[]))
    assert client.post("/api/podcasts", json={"url": "https://papo.test/vazio.xml"}).status_code == 422
    assert client.post("/api/podcasts", json={"url": "https://papo.test/some.xml"}).status_code == 503  # 404 do outro lado
    assert client.post("/api/podcasts", json={"url": "ftp://papo.test/feed"}).status_code == 422


def test_check_error_is_recorded_not_raised(world):
    url = _three(world)
    pod = client.post("/api/podcasts", json={"url": url}).json()
    world.serve(url, b"", status=500)
    r = client.post(f"/api/podcasts/{pod['id']}/check")
    assert r.status_code == 200 and r.json()["novos"] == 0 and "500" in r.json()["erro"]
    assert "500" in client.get("/api/podcasts").json()[0]["erro"]
    _three(world)  # feed voltou
    assert client.post(f"/api/podcasts/{pod['id']}/check").json()["erro"] is None


def test_scheduler_checks_only_due_and_active_podcasts(world):
    url = _three(world)
    pod = client.post("/api/podcasts", json={"url": url}).json()
    calls = len(world.calls)
    podcasts.run_cycle()  # recém-cadastrado: ainda não venceu
    assert len(world.calls) == calls

    db = SessionLocal()
    try:
        db.get(models.Podcast, pod["id"]).proxima_verificacao = NOW - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
    client.patch(f"/api/podcasts/{pod['id']}", json={"ativo": False})
    podcasts.run_cycle()
    assert len(world.calls) == calls  # pausado

    client.patch(f"/api/podcasts/{pod['id']}", json={"ativo": True})
    podcasts.run_cycle()
    assert len(world.calls) == calls + 1
    podcasts.run_cycle()  # e já foi reagendado
    assert len(world.calls) == calls + 1


def test_scheduler_applies_retention(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    ep = _episodes(pod["id"])["Episódio 3"]
    db = SessionLocal()
    try:
        db.get(models.PodcastEpisode, ep["id"]).baixado_em = NOW - timedelta(days=20)
        db.commit()
    finally:
        db.close()
    podcasts.run_cycle()
    assert _episodes(pod["id"])["Episódio 3"]["status"] == "removido"


def test_cover_is_fetched_from_the_feed_image(world):
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    url = "https://papo.test/c.xml"
    _feed(world, url, [("g1", "Com capa", NOW, "https://papo.test/c1.wav")], image="https://papo.test/capa.png")
    world.serve("https://papo.test/capa.png", png, headers={"content-type": "image/png"})
    pod = client.post("/api/podcasts", json={"url": url}).json()
    assert pod["has_cover"] is True
    r = client.get(f"/api/podcasts/{pod['id']}/cover")
    assert r.status_code == 200 and r.content == png
    # a faixa do episódio usa a mesma capa
    assert _episodes(pod["id"])["Com capa"]["track"]["has_cover"] is True


# ---------- "já ouvi" por usuário e permissões (com login obrigatório) ----------

@pytest.fixture
def login_required(monkeypatch):
    monkeypatch.setattr(get_settings(), "AUTH_REQUIRED", True)


def _user(role="user"):
    name = f"pod_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=hash_password(PW), is_active=True, role=role))
        db.commit()
    finally:
        db.close()
    token = client.post("/api/auth/login", json={"username": name, "password": PW}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_only_admins_manage_but_everyone_listens_and_downloads(world, login_required):
    admin, user = _user("admin"), _user()
    url = _three(world)
    assert client.post("/api/podcasts", json={"url": url}, headers=user).status_code == 403
    pod = client.post("/api/podcasts", json={"url": url}, headers=admin).json()
    assert client.patch(f"/api/podcasts/{pod['id']}", json={"ativo": False}, headers=user).status_code == 403
    assert client.post(f"/api/podcasts/{pod['id']}/check", headers=user).status_code == 403
    assert client.delete(f"/api/podcasts/{pod['id']}", headers=user).status_code == 403
    # ler a lista, os episódios e pedir um download vale para qualquer usuário logado
    assert [p["id"] for p in client.get("/api/podcasts", headers=user).json()] == [pod["id"]]
    eps = client.get(f"/api/podcasts/{pod['id']}/episodes", headers=user).json()
    old = next(e for e in eps if e["titulo"] == "Episódio 2")
    assert client.post(f"/api/podcasts/episodes/{old['id']}/download", headers=user).status_code == 202
    for method, path in [("GET", "/api/podcasts"), ("POST", "/api/podcasts"), ("PUT", "/api/podcasts/episodes/1/listened")]:
        assert client.request(method, path).status_code == 401


def test_listened_is_per_user(world, login_required):
    admin, ana, bia = _user("admin"), _user(), _user()
    pod = client.post("/api/podcasts", json={"url": _three(world)}, headers=admin).json()

    def ep(headers):
        return next(e for e in client.get(f"/api/podcasts/{pod['id']}/episodes", headers=headers).json() if e["titulo"] == "Episódio 3")

    def unheard(headers):
        return next(p for p in client.get("/api/podcasts", headers=headers).json())["nao_ouvidos"]

    e = ep(ana)
    assert e["ouvido"] is False and unheard(ana) == 1 and unheard(bia) == 1
    assert client.put(f"/api/podcasts/episodes/{e['id']}/listened", headers=ana).status_code == 204
    assert client.put(f"/api/podcasts/episodes/{e['id']}/listened", headers=ana).status_code == 204  # repetir não faz mal
    assert ep(ana)["ouvido"] is True and ep(bia)["ouvido"] is False
    assert unheard(ana) == 0 and unheard(bia) == 1
    assert client.delete(f"/api/podcasts/episodes/{e['id']}/listened", headers=ana).status_code == 204
    assert ep(ana)["ouvido"] is False and unheard(ana) == 1

    # o player avisa pelo id da faixa; faixa que não é de podcast é ignorada
    assert client.put(f"/api/podcasts/tracks/{e['track']['id']}/listened", headers=bia).status_code == 204
    assert ep(bia)["ouvido"] is True and ep(ana)["ouvido"] is False
    assert client.put("/api/podcasts/tracks/999999/listened", headers=bia).status_code == 204
    assert client.put("/api/podcasts/episodes/999999/listened", headers=bia).status_code == 404


def test_podcast_actions_are_audited(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    client.delete(f"/api/podcasts/{pod['id']}")
    actions = {a["action"] for a in client.get("/api/audit?limit=50").json()["items"]}
    assert {"podcast_added", "podcast_removed"} <= actions


# ---------- SSRF ----------

@pytest.fixture
def strict(monkeypatch, world):
    monkeypatch.setattr(get_settings(), "PODCASTS_ALLOW_PRIVATE_HOSTS", False)
    return world


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/feed.xml", "http://localhost/feed.xml", "http://10.0.0.5/feed.xml", "http://192.168.1.10:8080/f",
    "http://169.254.169.254/latest/meta-data/", "http://[::1]/feed", "http://[::ffff:127.0.0.1]/feed", "http://0.0.0.0/feed",
    "file:///etc/passwd", "gopher://93.184.216.34/", "http://user:pw@93.184.216.34/feed",
])
def test_private_and_odd_urls_are_refused(strict, url):
    r = client.post("/api/podcasts", json={"url": url})
    assert r.status_code == 422, (url, r.text)
    assert strict.calls == []  # nem tentou conectar


def test_redirect_to_a_private_address_is_refused(strict):
    strict.serve("http://93.184.216.34/feed.xml", status=302, headers={"location": "http://169.254.169.254/latest/meta-data/"})
    r = client.post("/api/podcasts", json={"url": "http://93.184.216.34/feed.xml"})
    assert r.status_code == 422 and "privada" in r.json()["detail"]
    assert [c[0] for c in strict.calls] == ["http://93.184.216.34/feed.xml"]  # o segundo salto nunca saiu


def test_public_redirects_are_followed(strict):
    items = [("g1", "Via redirect", NOW, "http://93.184.216.34/a.wav")]
    strict.serve("http://93.184.216.34/old.xml", status=301, headers={"location": "/new.xml"})
    _feed(strict, "http://93.184.216.34/new.xml", items)
    assert client.post("/api/podcasts", json={"url": "http://93.184.216.34/old.xml"}).status_code == 201


def test_redirect_loop_is_stopped(strict):
    strict.serve("http://93.184.216.34/a", status=302, headers={"location": "/b"})
    strict.serve("http://93.184.216.34/b", status=302, headers={"location": "/a"})
    r = client.post("/api/podcasts", json={"url": "http://93.184.216.34/a"})
    assert r.status_code == 422 and "Redirecionamentos" in r.json()["detail"]


def test_organizer_skips_episodes(world):
    pod = client.post("/api/podcasts", json={"url": _three(world)}).json()
    tid = _episodes(pod["id"])["Episódio 3"]["track"]["id"]
    plan = client.post("/api/organize").json()  # só pré-visualiza
    assert tid not in [m["track_id"] for m in plan["moves"]]
    assert plan["total"] == 0 and plan["external"] == 0  # o episódio nem entra na conta
