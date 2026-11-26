from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str = "sqlite:///./data/catalog.db"
    MUSIC_DIR: str = "./musicas"
    TRASH_DIR: str = "./trash"
    COVERS_DIR: str = "./data/covers"
    PORT: int = 8000
    DEBUG: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
