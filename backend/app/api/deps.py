import ipaddress
from typing import Generator, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.services.auth import decode_access_token
from app import models
from app.services.permissions import has_permission

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_session() -> Generator:
    yield from get_db()


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não autenticado. Token ausente.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    username: str = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido. Assunto ausente.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo.",
        )

    return user


def require_permission(permission: str):
    """Dependência: exige login (401) e a permissão indicada (403)."""

    def dep(user: models.User = Depends(get_current_user)) -> models.User:
        if not has_permission(user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você não tem permissão para isso.",
            )
        return user

    return dep


def get_optional_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[models.User]:
    """Usuário do token, ou None sem token. Token inválido continua sendo 401."""
    if not token:
        return None
    return get_current_user(token=token, db=db)


def require_user_if_protected(
    user: Optional[models.User] = Depends(get_optional_user),
) -> Optional[models.User]:
    """Exige login só quando AUTH_REQUIRED_FOR_CHANGES está ligado."""
    if get_settings().AUTH_REQUIRED_FOR_CHANGES and user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Faça login para executar esta ação.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _trusted(host: Optional[str], entries: list) -> bool:
    if not host:
        return False
    for e in entries:
        if host == e:
            return True
        try:
            if ipaddress.ip_address(host) in ipaddress.ip_network(e, strict=False):
                return True
        except ValueError:
            continue
    return False


def client_ip(request: Request) -> Optional[str]:
    """IP do cliente. Atrás de um proxy confiável (TRUSTED_PROXIES), usa o X-Forwarded-For:
    percorre a cadeia da direita para a esquerda e para no primeiro IP que não é proxy confiável,
    para que um cliente não consiga forjar o próprio IP."""
    peer = request.client.host if request.client else None
    trusted = [t.strip() for t in get_settings().TRUSTED_PROXIES.split(",") if t.strip()]
    if not trusted or not _trusted(peer, trusted):
        return peer
    chain = [x.strip() for x in request.headers.get("x-forwarded-for", "").split(",") if x.strip()]
    for hop in reversed(chain):
        if not _trusted(hop, trusted):
            return hop[:64]
    return peer


def registration_open(db: Session) -> bool:
    s = get_settings()
    if s.ALLOW_REGISTRATION is not None:
        return s.ALLOW_REGISTRATION
    if not s.AUTH_REQUIRED_FOR_CHANGES:
        return True
    return db.query(models.User.id).first() is None
