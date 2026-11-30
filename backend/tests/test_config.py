import pytest

from app.config import Settings


@pytest.mark.parametrize(
    "given",
    [
        "postgres://u:p@h:5432/d",
        "postgresql://u:p@h:5432/d",
        "postgresql+psycopg2://u:p@h:5432/d",
        "postgresql+psycopg://u:p@h:5432/d",
    ],
)
def test_postgres_urls_use_psycopg3(given):
    assert Settings(DATABASE_URL=given).DATABASE_URL == "postgresql+psycopg://u:p@h:5432/d"


def test_sqlite_url_is_untouched():
    assert Settings(DATABASE_URL="sqlite:///./x.db").DATABASE_URL == "sqlite:///./x.db"
