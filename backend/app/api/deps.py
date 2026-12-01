import ipaddress
import re
from typing import Generator, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.services.auth import MEDIA_SCOPE, decode_access_token
from app import models
from app.services.permissions import has_permission

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_session() -> Generator:
    yield from get_db()


CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "sonicaura"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _request_token(request: Request, header_token: Optional[str]) -> Optional[str]:
    """Token do cabeçalho Authorization (clientes de API) ou, na falta dele, o cookie de sessão.

    Autenticar só pelo cookie em métodos que alteram dados exige o cabeçalho
    `X-Requested-With: sonicaura`: um site de fora não consegue mandá-lo (CSRF), além de o cookie
    ser SameSite=Lax.
    """
    if header_token:
        return header_token
    cookie = request.cookies.get(get_settings().SESSION_COOKIE_NAME)
    if cookie and request.method not in _SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requisição recusada (proteção CSRF).")
    return cookie


def get_current_user(
    request: Request,
    header_token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    token = _request_token(request, header_token)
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

    if payload.get("scope") == MEDIA_SCOPE:  # o token de mídia só abre áudio e capas, via URL
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido para esta ação.",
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
    if int(payload.get("ver", 0)) != user.token_version:  # senha trocada depois da emissão do token
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão encerrada. Entre novamente.",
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


_MEDIA_PATH = re.compile(r"^/api/(stream/\d+|albums/\d+/cover)$")


def _media_user(request: Request, db: Session) -> Optional[models.User]:
    """<audio> e <img> não mandam cabeçalho: nas rotas de áudio e capa (GET) aceita ?token= com um
    token de mídia (escopo restrito). Qualquer outra combinação não vale."""
    token = request.query_params.get("token")
    if not token or request.method != "GET" or not _MEDIA_PATH.match(request.url.path):
        return None
    payload = decode_access_token(token)
    if not payload or payload.get("scope") != MEDIA_SCOPE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(models.User).filter(models.User.username == payload.get("sub")).first()
    if user is None or not user.is_active or int(payload.get("ver", 0)) != user.token_version:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário indisponível.")
    return user


def get_optional_user(
    request: Request,
    header_token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[models.User]:
    """Usuário do token/cookie, ou None sem credencial. Credencial inválida continua sendo 401."""
    token = _request_token(request, header_token)
    if not token:
        return _media_user(request, db)
    return get_current_user(request=request, header_token=token, db=db)


def permission_if_protected(permission: str):
    """Como `require_permission`, mas só vale com a proteção ligada (AUTH_REQUIRED ou
    AUTH_REQUIRED_FOR_CHANGES). Sem proteção o app é de uso livre, como antes."""

    def dep(user: Optional[models.User] = Depends(require_user_if_protected)) -> Optional[models.User]:
        if get_settings().protected and not has_permission(user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para isso.")
        return user

    return dep


def require_login_for_all(
    user: Optional[models.User] = Depends(get_optional_user),
) -> Optional[models.User]:
    """Dependência global: com AUTH_REQUIRED (padrão) nada funciona sem login."""
    if get_settings().AUTH_REQUIRED and user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Faça login para continuar.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_user_if_protected(
    user: Optional[models.User] = Depends(get_optional_user),
) -> Optional[models.User]:
    """Exige login quando há proteção ligada (AUTH_REQUIRED, ou AUTH_REQUIRED_FOR_CHANGES)."""
    if get_settings().protected and user is None:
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
    if not s.protected:
        return True
    return db.query(models.User.id).first() is None
