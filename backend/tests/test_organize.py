import os
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.organizer import TemplateError, sanitize_segment, validate_template
from tests.media import make_audio, needs_ffmpeg

pytestmark = pytest.mark.usefixtures("clean_db")

client = TestClient(app)
DEFAULT = "{Artista}/{Álbum}/{Número} - {Título}.{ext}"


def scan() -> dict:
    assert client.post("/api/scan").status_code == 202  # sem body = MUSIC_DIR
    for _ in range(600):
        st = client.get("/api/scan/status").json()
        if st["state"] != "running":
            assert st["state"] == "completed", st
            return st
        time.sleep(0.05)
    raise AssertionError("scan não terminou")


@pytest.fixture
def lib():
    """MUSIC_DIR vazio; limpo ao final."""
    d = get_settings().MUSIC_DIR

    def wipe():
        for name in os.listdir(d):
            p = os.path.join(d, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    wipe()
    yield d
    wipe()


def preview(template=None) -> dict:
    res = client.post("/api/organize", json={"template": template} if template else None)
    assert res.status_code == 200, res.text
    return res.json()


def execute(plan: dict, template=None):
    body = {"plan_hash": plan["plan_hash"]}
    if template:
        body["template"] = template
    return client.post("/api/organize", params={"dry_run": "false"}, json=body)


# ------------------------------------------------------------ unitários (sem ffmpeg)
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("AC/DC", "AC_DC"),
        ('What?: "Yes" <No> | *', 'What__ _Yes_ _No_ _ _'),
        ("  Espaços   demais.. ", "Espaços demais"),
        ("CON", "_CON"),
        ("nul.txt", "_nul.txt"),
        ("Álbum — Ção", "Álbum — Ção"),  # acentos e unicode preservados
        ("...", "Desconhecido"),
        ("", "Desconhecido"),
        ("Disco ()", "Disco"),
    ],
)
def test_sanitize_segment(raw, expected):
    assert sanitize_segment(raw) == expected


def test_sanitize_truncates_long_names():
    assert len(sanitize_segment("x" * 500)) <= 120


@pytest.mark.parametrize(
    "template",
    ["", "{Artista}/{Título}", "{Foo}/{Título}.{ext}", "/{Artista}/{Título}.{ext}", "../{Título}.{ext}",
     "{Artista}//{Título}.{ext}", "C:/{Título}.{ext}", "{Artista}\\{Título}.{ext}"],
)
def test_invalid_templates_rejected(template):
    with pytest.raises(TemplateError):
        validate_template(template)


def test_valid_template_ok():
    validate_template(DEFAULT)
    validate_template("{Gênero}/{Ano} - {Álbum}/{ArtistaFaixa} - {Título}.{ext}")


def test_api_rejects_bad_template_and_requires_preview(lib):
    assert client.post("/api/organize", json={"template": "{Nada}.{ext}"}).status_code == 422
    r = client.post("/api/organize", params={"dry_run": "false"})
    assert r.status_code == 400  # execução sem pré-visualização
    r = client.post("/api/organize", params={"dry_run": "false"}, json={"plan_hash": "inventado"})
    assert r.status_code == 409


# ------------------------------------------------------------ fluxo completo (ffmpeg)
@needs_ffmpeg
def test_preview_then_execute_moves_files_and_updates_db(lib):
    os.makedirs(f"{lib}/bagunca")
    make_audio(f"{lib}/bagunca/a.mp3", title="Speak to Me", artist="Pink Floyd", album="The Dark Side of the Moon", track="1", freq=300)
    make_audio(f"{lib}/bagunca/b.mp3", title="Money", artist="Pink Floyd", album="The Dark Side of the Moon", track="6", freq=400)
    make_audio(f"{lib}/bagunca/c.mp3", title="AC/DC: Live?", artist="AC/DC", album="Álbum", freq=500)  # sem número
    scan()

    plan = preview()
    assert (plan["total"], plan["to_move"], plan["conflicts"], plan["unchanged"]) == (3, 3, 0, 0)
    dests = sorted(m["para"] for m in plan["moves"])
    assert dests == [
        "AC_DC/Álbum/AC_DC_ Live_.mp3",  # sanitizado e sem o "NN - " (faixa sem número)
        "Pink Floyd/The Dark Side of the Moon/01 - Speak to Me.mp3",
        "Pink Floyd/The Dark Side of the Moon/06 - Money.mp3",
    ]
    # dry_run não mexe em nada
    assert os.path.isfile(f"{lib}/bagunca/a.mp3") and not os.path.exists(f"{lib}/Pink Floyd")

    res = execute(plan)
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["executed"] is True and out["moved"] == 3
    for d in dests:
        assert os.path.isfile(f"{lib}/{d}")
    assert not os.path.exists(f"{lib}/bagunca")  # pasta que ficou vazia foi removida

    # banco consistente: stream funciona e um novo scan não vê nada de novo
    st = scan()
    assert (st["added"], st["updated"], st["missing"], st["unchanged"]) == (0, 0, 0, 3)
    for t in client.get("/api/tracks").json():
        assert client.get(f"/api/stream/{t['id']}").status_code == 200
    again = preview()
    assert again["to_move"] == 0 and again["unchanged"] == 3  # idempotente


@needs_ffmpeg
def test_execute_refused_when_library_changed_after_preview(lib):
    make_audio(f"{lib}/a.mp3", title="A", artist="X", album="Y", track="1")
    scan()
    plan = preview()
    make_audio(f"{lib}/b.mp3", title="B", artist="X", album="Y", track="2", freq=700)
    scan()  # a biblioteca mudou depois da pré-visualização
    assert execute(plan).status_code == 409
    assert os.path.isfile(f"{lib}/a.mp3")  # nada foi movido


@needs_ffmpeg
def test_collisions_never_overwrite(lib):
    # duas faixas com o mesmo destino
    os.makedirs(f"{lib}/x")
    make_audio(f"{lib}/x/1.mp3", title="Igual", artist="A", album="B", track="1", freq=300)
    make_audio(f"{lib}/y.mp3", title="Igual", artist="A", album="B", track="1", freq=400)
    # e uma que cairia em cima de um arquivo existente que não é faixa da biblioteca
    make_audio(f"{lib}/z.mp3", title="Ocupado", artist="C", album="D", track="2", freq=500)
    scan()
    # arquivo que NÃO é da biblioteca (surgiu depois do scan) ocupa o destino
    os.makedirs(f"{lib}/C/D")
    with open(f"{lib}/C/D/02 - Ocupado.mp3", "wb") as f:
        f.write(b"nao-me-sobrescreva")

    plan = preview()
    assert plan["conflicts"] == 3 and plan["to_move"] == 0
    reasons = {m["motivo"] for m in plan["moves"]}
    assert any("mesmo destino" in r for r in reasons) and any("sobrescrito" in r for r in reasons)

    out = execute(plan).json()
    assert out["moved"] == 0
    assert open(f"{lib}/C/D/02 - Ocupado.mp3", "rb").read() == b"nao-me-sobrescreva"
    assert os.path.isfile(f"{lib}/z.mp3") and os.path.isfile(f"{lib}/y.mp3")


@needs_ffmpeg
def test_conflicts_are_skipped_but_others_still_move(lib):
    make_audio(f"{lib}/ok.mp3", title="Livre", artist="A", album="B", track="1", freq=300)
    make_audio(f"{lib}/z.mp3", title="Ocupado", artist="C", album="D", track="2", freq=500)
    scan()
    os.makedirs(f"{lib}/C/D")
    open(f"{lib}/C/D/02 - Ocupado.mp3", "wb").write(b"x")  # ocupa o destino, fora da biblioteca
    plan = preview()
    assert (plan["to_move"], plan["conflicts"]) == (1, 1)
    assert execute(plan).json()["moved"] == 1
    assert os.path.isfile(f"{lib}/A/B/01 - Livre.mp3") and os.path.isfile(f"{lib}/z.mp3")


@needs_ffmpeg
def test_failure_midway_rolls_everything_back(lib, monkeypatch):
    import app.services.organizer as org

    for i, name in enumerate(["a", "b", "c"], 1):
        make_audio(f"{lib}/{name}.mp3", title=f"T{i}", artist="Art", album="Alb", track=str(i), freq=300 + i * 100)
    scan()
    plan = preview()
    assert plan["to_move"] == 3

    real_move, calls = shutil.move, {"n": 0}

    def flaky(src, dest, *a, **k):
        calls["n"] += 1
        if calls["n"] == 3:  # o terceiro movimento falha
            raise OSError("disco cheio (simulado)")
        return real_move(src, dest, *a, **k)

    monkeypatch.setattr(org.shutil, "move", flaky)
    res = execute(plan)
    monkeypatch.undo()
    assert res.status_code == 500 and "Nenhum arquivo foi alterado" in res.json()["detail"]

    for name in "abc":  # tudo voltou ao lugar
        assert os.path.isfile(f"{lib}/{name}.mp3")
    assert not os.path.exists(f"{lib}/Art")  # pastas criadas foram removidas
    st = scan()
    assert (st["added"], st["updated"], st["missing"]) == (0, 0, 0)  # banco não mudou


@needs_ffmpeg
def test_custom_template_and_external_tracks_untouched(lib):
    import tempfile

    make_audio(f"{lib}/a.mp3", title="Um", artist="Quem", album="Onde", track="3", genre="Rock", date="1999")
    scan()
    t = "{Gênero}/{Ano} - {Álbum}/{ArtistaFaixa} - {Título}.{ext}"
    plan = preview(t)
    assert plan["moves"][0]["para"] == "Rock/1999 - Onde/Quem - Um.mp3"
    assert execute(plan, t).status_code == 200
    assert os.path.isfile(f"{lib}/Rock/1999 - Onde/Quem - Um.mp3")

    # faixas fora do MUSIC_DIR (caminho absoluto) não são mexidas
    with tempfile.TemporaryDirectory() as ext_dir:
        make_audio(f"{ext_dir}/fora.mp3", title="Fora", artist="Z", album="W", freq=900)
        assert client.post("/api/scan", json={"music_dir": ext_dir}).status_code == 202
        scan_done = None
        for _ in range(200):
            scan_done = client.get("/api/scan/status").json()
            if scan_done["state"] != "running":
                break
            time.sleep(0.05)
        plan = preview(t)
        assert plan["external"] == 1
        assert all("Fora" not in m["titulo"] for m in plan["moves"])
        assert os.path.isfile(f"{ext_dir}/fora.mp3")
