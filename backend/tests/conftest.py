"""Os testes usam um banco SQLite temporário, nunca o data/catalog.db real."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="sonicaura-tests-")
# TEST_DATABASE_URL permite rodar a suíte contra PostgreSQL (o banco é recriado do zero!)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{os.path.join(_tmp, 'test.db')}"
os.environ["MUSIC_DIR"] = os.path.join(_tmp, "musicas")
os.environ["TRASH_DIR"] = os.path.join(_tmp, "trash")
os.environ["EXPORT_DIR"] = os.path.join(_tmp, "export")
os.environ["COVERS_DIR"] = os.path.join(_tmp, "covers")
os.environ["PODCASTS_DIR"] = os.path.join(_tmp, "podcasts")
os.environ["PODCASTS_ENABLED"] = "false"  # sem checagem automática em segundo plano nos testes
os.environ["AUTH_REQUIRED"] = "false"  # a suíte antiga roda sem login; test_login_required liga a exigência
os.environ["SECRET_KEY_FILE"] = os.path.join(_tmp, "secret_key")  # nunca toca no data/ real
os.environ["ENABLE_FINGERPRINT"] = "false"  # ligado só no teste específico
os.environ["ALLOW_SCAN_OUTSIDE_MUSIC_DIR"] = "true"  # os testes escaneiam pastas temporárias; test_security cobre o bloqueio
os.makedirs(os.environ["MUSIC_DIR"], exist_ok=True)

from app.database import Base, engine  # noqa: E402
import app.models  # noqa: E402,F401

if os.environ.get("TEST_DATABASE_URL"):
    Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)


import shutil  # noqa: E402

import httpx2 as httpx  # noqa: E402
import pytest  # noqa: E402

# O login agora grava um cookie de sessão. Os TestClient dos testes são compartilhados por módulo; se
# guardassem esse cookie, um login "vazaria" para as requisições seguintes. Então o jar fica desligado
# e test_session_cookie manda o cabeçalho Cookie explicitamente.
httpx.Cookies.extract_cookies = lambda self, response: None


@pytest.fixture
def clean_db():
    """Biblioteca, lixeira e cache de capas vazios."""
    from app import models
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        for model in (models.EpisodeListen, models.PodcastEpisode, models.Podcast, models.TrackLyrics, models.UserQueue, models.TrackPlay, models.Favorite, models.PlaylistTrack, models.Playlist, models.TrashedItem, models.Track, models.License, models.Album, models.Artist):
            db.query(model).delete()
        db.commit()
    finally:
        db.close()
    shutil.rmtree(os.environ["TRASH_DIR"], ignore_errors=True)
    shutil.rmtree(os.environ["COVERS_DIR"], ignore_errors=True)
    yield
