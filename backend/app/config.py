import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic import field_validator, model_validator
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
    # Raiz das exportações de playlist (cópia dos arquivos para uma pasta). A pessoa escolhe só uma subpasta
    # dentro dela; para copiar para um pendrive, monte-o aqui (ou aponte EXPORT_DIR para o ponto de montagem).
    EXPORT_DIR: str = "./data/export"
    COVERS_DIR: str = "./data/covers"
    PORT: int = 8000
    # Podcasts: onde os episódios baixados ficam (fora do MUSIC_DIR, para o scan e a organização
    # nunca mexerem neles), de quanto em quanto tempo os feeds são consultados e quantos dias um
    # episódio baixado é mantido (0 = para sempre). PODCASTS_ENABLED=false desliga só a checagem
    # automática; adicionar, checar e baixar à mão continuam funcionando.
    PODCASTS_DIR: str = "./data/podcasts"
    PODCASTS_ENABLED: bool = True
    PODCASTS_CHECK_INTERVAL_MINUTES: int = 60
    PODCASTS_RETENTION_DAYS: int = 15
    PODCASTS_MAX_EPISODE_MB: int = 500
    # Por segurança, feeds e áudios em endereços locais/privados (localhost, 192.168.x.x…) são recusados:
    # sem isso, quem cadastra um feed poderia fazer o servidor acessar a sua rede interna.
    PODCASTS_ALLOW_PRIVATE_HOSTS: bool = False
    # Regra padrão da organização automática (tokens: {Artista} {ArtistaFaixa} {Álbum} {Número} {Título} {Ano} {Gênero} {ext})
    ORGANIZE_TEMPLATE: str = "{Artista}/{Álbum}/{Número} - {Título}.{ext}"
    # Camada 4 de duplicatas (CPU intensiva); precisa de libchromaprint/fpcalc + ffmpeg
    ENABLE_FINGERPRINT: bool = True
    # Threads usadas para calcular fingerprints (cada uma roda um fpcalc/ffmpeg)
    FINGERPRINT_WORKERS: int = 4
    DEBUG: bool = False
    # Sugestões de metadados e capas pelo MusicBrainz (serviço de terceiros). Desligado por padrão: ao ligar,
    # título, artista, álbum e duração das faixas consultadas saem do servidor. O MusicBrainz exige que o
    # app se identifique: informe um e-mail ou site de contato em MUSICBRAINZ_CONTACT.
    MUSICBRAINZ_ENABLED: bool = False
    MUSICBRAINZ_CONTACT: str = ""
    # Identificação pelo som (AcoustID): precisa do MusicBrainz ligado, de libchromaprint/fpcalc e de uma
    # chave de aplicação gratuita (https://acoustid.org/new-application). Envia a impressão sonora da faixa.
    ACOUSTID_API_KEY: str = ""
    ACOUSTID_URL: str = "https://api.acoustid.org/v2/lookup"
    # Letras pelo LRCLIB (serviço aberto, sem chave). Ao ligar, título, artista, álbum e duração da faixa
    # são enviados ao LRCLIB quando alguém pede a letra. Usa o mesmo contato do MusicBrainz no User-Agent.
    LRCLIB_ENABLED: bool = False
    LRCLIB_URL: str = "https://lrclib.net/api"
    MUSICBRAINZ_URL: str = "https://musicbrainz.org/ws/2"
    COVERART_URL: str = "https://coverartarchive.org"
    # Permite o scan de pastas fora de MUSIC_DIR (via `music_dir` na API). Desligado por segurança.
    ALLOW_SCAN_OUTSIDE_MUSIC_DIR: bool = False
    # Proxies reversos confiáveis (IPs ou CIDRs, separados por vírgula). Só deles aceitamos
    # o X-Forwarded-For para descobrir o IP real do cliente (auditoria e limite de login).
    TRUSTED_PROXIES: str = ""
    # Origens permitidas no CORS, separadas por vírgula
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Padrão: TODA a API (listas, streaming, capas, alterações) exige login; só /api/health e o
    # login/cadastro ficam abertos. Com False, volta ao modo antigo, sem login obrigatório.
    AUTH_REQUIRED: bool = True
    # Modo intermediário (só vale com AUTH_REQUIRED=false): só rotas que alteram dados e o log
    # de atividade exigem login.
    AUTH_REQUIRED_FOR_CHANGES: bool = False
    # None = automático: com login obrigatório só a primeira conta (a do administrador) pode se
    # cadastrar sozinha, as demais são criadas por um admin; sem login obrigatório o cadastro é livre.
    ALLOW_REGISTRATION: Optional[bool] = None

    @property
    def protected(self) -> bool:
        """Há algum nível de login obrigatório."""
        return self.AUTH_REQUIRED or self.AUTH_REQUIRED_FOR_CHANGES

    # Autenticação JWT. Sem SECRET_KEY própria, uma chave aleatória é gerada uma vez e guardada
    # em SECRET_KEY_FILE (o valor padrão do código é público e não serve para assinar tokens).
    SECRET_KEY: str = DEFAULT_SECRET_KEY
    SECRET_KEY_FILE: str = "./data/secret_key"
    # Vida do token usado só para ler áudio e capas (vai na URL, pois <audio>/<img> não mandam cabeçalho)
    MEDIA_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 dias

    # Sessão do navegador: o login também grava o token num cookie httpOnly (o JavaScript não o lê).
    # Atrás de HTTPS, ligue SESSION_COOKIE_SECURE=true.
    SESSION_COOKIE_NAME: str = "sonicaura_session"
    SESSION_COOKIE_SECURE: bool = False
    # Limite de tentativas de login por IP+usuário na janela (0 desliga)
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 300

    # Retenção do log de atividade (dias; 0 = guardar para sempre). "Começou a ouvir" é o que mais
    # cresce e o que menos importa depois de um tempo, então tem prazo próprio e mais curto.
    AUDIT_PLAY_RETENTION_DAYS: int = 90
    AUDIT_RETENTION_DAYS: int = 365  # todas as outras ações (logins, scans, edições, usuários…)

    @model_validator(mode="after")
    def _own_secret_key(self) -> "Settings":
        if self.SECRET_KEY != DEFAULT_SECRET_KEY:
            return self
        path = Path(self.SECRET_KEY_FILE)
        try:
            if path.is_file() and path.read_text().strip():
                self.SECRET_KEY = path.read_text().strip()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                key = secrets.token_urlsafe(48)
                path.write_text(key)
                try:
                    path.chmod(0o600)
                except OSError:
                    pass
                self.SECRET_KEY = key
        except OSError:
            logging.getLogger(__name__).warning(
                "Não foi possível ler/gravar %s: defina SECRET_KEY no .env.", path
            )
        return self


def validate_settings(settings: "Settings") -> None:
    """Recusa configurações inseguras: proteção ligada com o segredo JWT público do código."""
    if settings.SECRET_KEY == DEFAULT_SECRET_KEY and settings.protected:
        raise RuntimeError(
            "Com login obrigatório é preciso uma SECRET_KEY própria (o valor padrão é público; "
            "não consegui gerar uma em SECRET_KEY_FILE). "
            "Gere um com: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
