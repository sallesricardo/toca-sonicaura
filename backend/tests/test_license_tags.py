"""Licença declarada no arquivo: o scan guarda o texto, associa a licença cadastrada só quando a faixa
não tem uma, e nunca sobrescreve a escolha do administrador."""
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services.license_tags import file_license_status, license_key, match_license, read_license_info
from tests.media import make_audio, needs_ffmpeg

client = TestClient(app)

BY = "https://creativecommons.org/licenses/by/4.0/"


@pytest.mark.parametrize("a,b", [
    ("https://creativecommons.org/licenses/by/4.0/deed.pt-br", "http://www.creativecommons.org/licenses/by/4.0"),
    ("© 2020 Fulano. Licensed under CC BY: https://creativecommons.org/licenses/by/4.0/legalcode.", BY),
])
def test_license_key_ignores_scheme_language_and_noise(a, b):
    assert license_key(a) == license_key(b) == "cc:licenses/by/4.0"


def test_license_key_distinguishes_variants_and_ignores_plain_text():
    assert license_key("https://creativecommons.org/licenses/by-nc/4.0/") != license_key(BY)
    assert license_key("© 2020 Fulano. Todos os direitos reservados.") is None
    assert license_key("https://example.org/termos/") == "example.org/termos"


def _lic(url=BY):
    return models.License(codigo="X", nome="X", url=url)


def test_status_compares_with_the_track_license():
    same, other = _lic(), _lic("https://creativecommons.org/licenses/by-sa/4.0/")
    text = f"© Fulano · {BY}"
    assert file_license_status(text, same, [same, other])["situacao"] == "igual"
    assert file_license_status(text, other, [same, other])["situacao"] == "diferente"
    assert file_license_status(text, None, [same])["licenca_codigo"] == "X"
    assert file_license_status("© Fulano", other, [other])["situacao"] == "informativa"
    assert file_license_status(None, other, [other]) is None
    assert match_license("sem link", [same]) is None


def _scan(directory):
    r = client.post("/api/scan", json={"music_dir": directory})
    assert r.status_code in (202, 409)
    import time
    for _ in range(100):
        if client.get("/api/scan/status").json()["state"] != "running":
            return
        time.sleep(0.1)


def _find(title):
    return client.get("/api/tracks", params={"q": title}).json()[0]


@needs_ffmpeg
@pytest.mark.parametrize("fmt", ["mp3", "flac", "ogg"])
def test_reads_copyright_and_license_link_from_tags(fmt):
    path = os.path.join(tempfile.mkdtemp(prefix="lic-"), f"a.{fmt}")
    make_audio(path, title="x", copyright=f"© 2020 Fulano. {BY}")
    info = read_license_info(path)
    assert "Fulano" in info["licenca_arquivo"] and "by/4.0" in info["licenca_arquivo"]


@needs_ffmpeg
def test_scan_fills_missing_license_but_never_overwrites_and_notes_the_difference():
    import uuid
    tag = uuid.uuid4().hex[:8]
    d = tempfile.mkdtemp(prefix="lic-scan-")
    make_audio(os.path.join(d, "a.flac"), title=f"Livre {tag}", copyright=f"Fulano {BY}")
    make_audio(os.path.join(d, "b.flac"), title=f"Presa {tag}", freq=550, copyright=f"Fulano {BY}")
    make_audio(os.path.join(d, "c.flac"), title=f"Sem {tag}", freq=660, copyright="© Fulano, todos os direitos reservados")
    code = f"CC-{tag}"
    lic = client.post("/api/licenses", json={"codigo": code, "nome": "BY teste", "url": BY + "deed.pt-br"}).json()
    other = client.post("/api/licenses", json={"codigo": f"O-{tag}", "nome": "Outra", "url": "https://example.org/x"}).json()

    _scan(d)  # primeiro scan: cadastra as faixas
    # "Presa" já tinha licença própria definida pelo admin -> reescrevemos o arquivo e escaneamos de novo
    presa = _find(f"Presa {tag}")
    db = SessionLocal()
    try:
        t = db.get(models.Track, presa["id"])
        t.licenca_id = other["id"]
        t.mtime = 0  # força a releitura
        db.commit()
    finally:
        db.close()
    _scan(d)

    livre = _find(f"Livre {tag}")
    assert livre["licenca_codigo"] == code  # preenchida pelo link do arquivo
    assert _find(f"Presa {tag}")["licenca_codigo"] == f"O-{tag}"  # a escolha do admin ficou
    assert _find(f"Sem {tag}")["licenca_codigo"] is None  # só texto: não inventa licença

    info = client.get(f"/api/tracks/{presa['id']}/info").json()["licenca"]
    assert info["codigo"] == f"O-{tag}"
    assert info["arquivo"]["situacao"] == "diferente" and "creativecommons" in info["arquivo"]["texto"]
    assert info["arquivo"]["licenca_codigo"] == code
    assert client.get(f"/api/tracks/{livre['id']}/info").json()["licenca"]["arquivo"]["situacao"] == "igual"
    sem = client.get(f"/api/tracks/{_find(f'Sem {tag}')['id']}/info").json()["licenca"]["arquivo"]
    assert sem["situacao"] == "informativa" and sem["licenca_codigo"] is None
    assert lic["id"]


@needs_ffmpeg
def test_reads_id3_link_frames_origin_and_m4a_copyright():
    from mutagen.id3 import ID3, WCOP, WOAF

    d = tempfile.mkdtemp(prefix="lic-id3-")
    mp3 = os.path.join(d, "a.mp3")
    make_audio(mp3, title="x")
    tags = ID3(mp3)
    tags.add(WCOP(url=BY))
    tags.add(WOAF(url="https://fma.example/faixa"))
    tags.save()
    info = read_license_info(mp3)
    assert info["licenca_arquivo"] == BY and info["origem_url"] == "https://fma.example/faixa"

    m4a = os.path.join(d, "a.m4a")
    make_audio(m4a, title="x", copyright=f"Fulano {BY}")
    assert "by/4.0" in (read_license_info(m4a)["licenca_arquivo"] or "")
    assert read_license_info(os.path.join(d, "nao-existe.mp3")) == {"licenca_arquivo": None, "origem_url": None}


@needs_ffmpeg
def test_reread_licenses_job_updates_existing_tracks_without_overwriting():
    import uuid
    tag = uuid.uuid4().hex[:8]
    d = tempfile.mkdtemp(prefix="lic-reread-")
    make_audio(os.path.join(d, "a.flac"), title=f"Antiga {tag}")
    _scan(d)
    antiga = _find(f"Antiga {tag}")
    assert antiga["licenca_codigo"] is None

    # o arquivo ganha a licença por fora, sem mudar mtime/tamanho do ponto de vista do scan normal
    from mutagen.flac import FLAC
    path = os.path.join(d, "a.flac")
    st = os.stat(path)
    f = FLAC(path)
    url = f"https://example.org/lic-{tag}"
    f["copyright"] = f"Fulano {url}"
    f.save()
    os.utime(path, (st.st_atime, st.st_mtime))
    code = f"CC-{tag}"
    client.post("/api/licenses", json={"codigo": code, "nome": "BY", "url": url})

    r = client.post("/api/scan/licenses")
    assert r.status_code in (202, 409)
    import time
    for _ in range(100):
        status = client.get("/api/scan/status").json()
        if status["state"] != "running":
            break
        time.sleep(0.1)
    assert status["kind"] == "licenses" and status["state"] == "completed" and status["updated"] >= 1
    assert _find(f"Antiga {tag}")["licenca_codigo"] == code
    again = client.post("/api/scan/licenses")
    assert again.status_code == 202
