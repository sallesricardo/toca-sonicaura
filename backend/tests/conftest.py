"""Os testes usam um banco SQLite temporário, nunca o data/catalog.db real."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="sonicaura-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'test.db')}"
os.environ["MUSIC_DIR"] = os.path.join(_tmp, "musicas")
os.environ["TRASH_DIR"] = os.path.join(_tmp, "trash")
os.environ["ENABLE_FINGERPRINT"] = "false"  # ligado só no teste específico
os.makedirs(os.environ["MUSIC_DIR"], exist_ok=True)

from app.database import Base, engine  # noqa: E402
import app.models  # noqa: E402,F401

Base.metadata.create_all(bind=engine)
