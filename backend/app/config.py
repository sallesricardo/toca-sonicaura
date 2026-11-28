from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str = "sqlite:///./data/catalog.db"
    MUSIC_DIR: str = "./musicas"
    TRASH_DIR: str = "./trash"
    COVERS_DIR: str = "./data/covers"
    PORT: int = 8000
    # Regra padrão da organização automática (tokens: {Artista} {ArtistaFaixa} {Álbum} {Número} {Título} {Ano} {Gênero} {ext})
    ORGANIZE_TEMPLATE: str = "{Artista}/{Álbum}/{Número} - {Título}.{ext}"
    # Camada 4 de duplicatas (CPU intensiva); precisa de libchromaprint/fpcalc + ffmpeg
    ENABLE_FINGERPRINT: bool = True
    DEBUG: bool = False
    # Origens permitidas no CORS, separadas por vírgula
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Autenticação JWT
    SECRET_KEY: str = "toca-sonicaura-secret-key-change-in-prod-1234567890"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias


@lru_cache
def get_settings() -> Settings:
    return Settings()
