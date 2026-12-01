from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
import bcrypt
import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    """Gera o hash da senha usando bcrypt com salt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica se a senha em texto puro corresponde ao hash armazenado."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Gera um token JWT com expiração configurada."""
    settings = get_settings()
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodifica e valida o token JWT."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        return payload
    except (jwt.PyJWTError, Exception):
        return None


MEDIA_SCOPE = "media"


def create_media_token(username: str, version: int = 0) -> str:
    """Token só para ler áudio e capas: vai na URL e não vale para mais nada."""
    return create_access_token(
        {"sub": username, "scope": MEDIA_SCOPE, "ver": version},
        expires_delta=timedelta(minutes=get_settings().MEDIA_TOKEN_EXPIRE_MINUTES),
    )


def set_session_cookie(response, token: str) -> None:
    """Grava o token no cookie de sessão do navegador (httpOnly, SameSite=Lax)."""
    cfg = get_settings()
    response.set_cookie(
        cfg.SESSION_COOKIE_NAME, token,
        max_age=cfg.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True, samesite="lax", secure=cfg.SESSION_COOKIE_SECURE, path="/",
    )


def issue_session_token(user) -> str:
    return create_access_token(data={"sub": user.username, "ver": user.token_version})
