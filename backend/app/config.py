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

    # Autenticação JWT
    SECRET_KEY: str = "toca-sonicaura-secret-key-change-in-prod-1234567890"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias


@lru_cache
def get_settings() -> Settings:
    return Settings()
