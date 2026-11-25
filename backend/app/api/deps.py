from typing import Generator
from fastapi import Depends
from app.database import SessionLocal, get_db


def get_session() -> Generator:
    yield from get_db()
