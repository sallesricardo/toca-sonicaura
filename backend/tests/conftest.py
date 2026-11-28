"""Os testes usam um banco SQLite temporário, nunca o data/catalog.db real."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="sonicaura-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'test.db')}"
os.environ["MUSIC_DIR"] = os.path.join(_tmp, "musicas")
os.environ["TRASH_DIR"] = os.path.join(_tmp, "trash")
os.environ["COVERS_DIR"] = os.path.join(_tmp, "covers")
os.environ["ENABLE_FINGERPRINT"] = "false"  # ligado só no teste específico
os.makedirs(os.environ["MUSIC_DIR"], exist_ok=True)

from app.database import Base, engine  # noqa: E402
import app.models  # noqa: E402,F401

Base.metadata.create_all(bind=engine)


import shutil  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture
def clean_db():
    """Biblioteca, lixeira e cache de capas vazios."""
    from app import models
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        for model in (models.TrashedItem, models.Track, models.Album, models.Artist):
            db.query(model).delete()
        db.commit()
    finally:
        db.close()
    shutil.rmtree(os.environ["TRASH_DIR"], ignore_errors=True)
    shutil.rmtree(os.environ["COVERS_DIR"], ignore_errors=True)
    yield
