from functools import lru_cache
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_SECRET_KEY = "toca-sonicaura-secret-key-change-in-prod-1234567890"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str = "sqlite:///./data/catalog.db"

    @field_validator("DATABASE_URL")
    @classmethod
    def _use_psycopg3(cls, url: str) -> str:
        """O driver é o psycopg 3: `postgres://`, `postgresql://` e `+psycopg2` (que o SQLAlchemy
        resolveria para o psycopg2, que não é mais dependência) passam a usar `+psycopg`."""
        for old in ("postgresql+psycopg2://", "postgresql://", "postgres://"):
            if url.startswith(old):
                return "postgresql+psycopg://" + url[len(old):]
        return url
    MUSIC_DIR: str = "./musicas"
    TRASH_DIR: str = "./trash"
    COVERS_DIR: str = "./data/covers"
    PORT: int = 8000
    # Regra padrão da organização automática (tokens: {Artista} {ArtistaFaixa} {Álbum} {Número} {Título} {Ano} {Gênero} {ext})
    ORGANIZE_TEMPLATE: str = "{Artista}/{Álbum}/{Número} - {Título}.{ext}"
    # Camada 4 de duplicatas (CPU intensiva); precisa de libchromaprint/fpcalc + ffmpeg
    ENABLE_FINGERPRINT: bool = True
    # Threads usadas para calcular fingerprints (cada uma roda um fpcalc/ffmpeg)
    FINGERPRINT_WORKERS: int = 4
    DEBUG: bool = False
    # Permite o scan de pastas fora de MUSIC_DIR (via `music_dir` na API). Desligado por segurança.
    ALLOW_SCAN_OUTSIDE_MUSIC_DIR: bool = False
    # Proxies reversos confiáveis (IPs ou CIDRs, separados por vírgula). Só deles aceitamos
    # o X-Forwarded-For para descobrir o IP real do cliente (auditoria e limite de login).
    TRUSTED_PROXIES: str = ""
    # Origens permitidas no CORS, separadas por vírgula
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Se True, rotas que alteram dados (e o log de atividade) exigem login.
    AUTH_REQUIRED_FOR_CHANGES: bool = False
    # None = automático: aberto, exceto com proteção ligada e já existindo usuários.
    ALLOW_REGISTRATION: Optional[bool] = None

    # Autenticação JWT
    SECRET_KEY: str = DEFAULT_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias
    # Limite de tentativas de login por IP+usuário na janela (0 desliga)
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 300


def validate_settings(settings: "Settings") -> None:
    """Recusa configurações inseguras: proteção ligada com o segredo JWT público do código."""
    if settings.SECRET_KEY == DEFAULT_SECRET_KEY and settings.AUTH_REQUIRED_FOR_CHANGES:
        raise RuntimeError(
            "AUTH_REQUIRED_FOR_CHANGES=true exige trocar SECRET_KEY (o valor padrão é público). "
            "Gere um com: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
