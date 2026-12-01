from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app import models
from app.schemas import UserCreate, UserRead, Token, UserLogin
from app.services.auth import hash_password, verify_password, create_access_token, create_media_token
from app.config import get_settings
from app.api.deps import get_current_user, client_ip, registration_open
from app.services import audit, ratelimit
from app.services.permissions import ROLE_ADMIN, ROLE_USER, active_admins

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(request: Request, user_in: UserCreate, db: Session = Depends(get_db)):
    """Cria uma nova conta de usuário com senha hasheada (bcrypt)."""
    if not registration_open(db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O cadastro de novos usuários está desativado.",
        )
    username_clean = user_in.username.strip()
    if not username_clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de usuário não pode ser vazio.",
        )

    existing = (
        db.query(models.User)
        .filter(models.User.username == username_clean)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de usuário já está em uso.",
        )

    hashed_pw = hash_password(user_in.password)
    user = models.User(
        username=username_clean,
        hashed_password=hashed_pw,
        is_active=True,
        # a primeira conta (enquanto não há administrador ativo) vira administradora
        role=ROLE_USER if active_admins(db) else ROLE_ADMIN,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit.record(db, "register", username=user.username, ip=client_ip(request))
    return user


@router.post("/login", response_model=Token)
def login(request: Request, response: Response, payload: UserLogin, db: Session = Depends(get_db)):
    """Autentica o usuário: devolve o token JWT Bearer e grava a sessão num cookie httpOnly."""
    username_clean = payload.username.strip()
    ip = client_ip(request)
    wait = ratelimit.retry_after(ip, username_clean)
    if wait:
        audit.record(db, "login_blocked", username=username_clean[:100] or None, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas de login. Tente novamente em {wait} s.",
            headers={"Retry-After": str(wait)},
        )
    user = (
        db.query(models.User)
        .filter(models.User.username == username_clean)
        .first()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        ratelimit.record_failure(ip, username_clean)
        audit.record(db, "login_failed", username=username_clean[:100] or None, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo.",
        )

    ratelimit.clear(ip, username_clean)
    audit.record(db, "login_success", username=user.username, ip=ip)
    access_token = create_access_token(data={"sub": user.username})
    cfg = get_settings()
    response.set_cookie(
        cfg.SESSION_COOKIE_NAME, access_token,
        max_age=cfg.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True, samesite="lax", secure=cfg.SESSION_COOKIE_SECURE, path="/",
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    """Encerra a sessão do navegador (apaga o cookie). Não exige login: sair sempre funciona."""
    cfg = get_settings()
    response.delete_cookie(cfg.SESSION_COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=cfg.SESSION_COOKIE_SECURE)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
def get_current_user_profile(current_user: models.User = Depends(get_current_user)):
    """Retorna os dados do usuário autenticado a partir do token JWT."""
    return current_user


@router.get("/media-token")
def media_token(current_user: models.User = Depends(get_current_user)):
    """Token de escopo restrito para tocar áudio e mostrar capas (vai em `?token=` nas URLs)."""
    from app.config import get_settings

    return {
        "token": create_media_token(current_user.username),
        "expires_in": get_settings().MEDIA_TOKEN_EXPIRE_MINUTES * 60,
    }
