from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, get_current_user, require_permission
from app.database import get_db
from app.schemas import AdminUserCreate, AdminUserUpdate, PasswordChange, UserListItem, UserRead
from app.services import audit, ratelimit
from app.services.auth import hash_password, issue_session_token, set_session_cookie, verify_password
from app.services.permissions import ROLES, ROLE_ADMIN, USERS_MANAGE, active_admins

router = APIRouter(prefix="/users", tags=["users"])

LAST_ADMIN = "Deve existir pelo menos um administrador ativo."


def _get(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return user


def _check_role(role: str) -> str:
    if role not in ROLES:
        raise HTTPException(status_code=422, detail=f"Papel inválido. Use: {', '.join(ROLES)}.")
    return role


def _is_active_admin(u: models.User) -> bool:
    return u.is_active and u.role == ROLE_ADMIN


@router.get("", response_model=List[UserListItem])
def list_users(
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    """Usuários com a última atividade conhecida (do log de atividade: logins, reproduções, edições…).

    Só leitura da biblioteca não entra no log, e registros antigos somem com a retenção: é uma
    estimativa, não um "visto por último" exato."""
    last = dict(
        db.query(models.AuditLog.username, func.max(models.AuditLog.created_at))
        .filter(models.AuditLog.username.isnot(None))
        .group_by(models.AuditLog.username)
        .all()
    )
    out = []
    for u in db.query(models.User).order_by(models.User.id).all():
        item = UserListItem.model_validate(u)
        item.last_activity = last.get(u.username)
        out.append(item)
    return out


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    username = payload.username.strip()
    if not username:
        raise HTTPException(status_code=422, detail="Nome de usuário não pode ser vazio.")
    role = _check_role(payload.role)
    if db.query(models.User.id).filter(func.lower(models.User.username) == username.lower()).first():
        raise HTTPException(status_code=409, detail="Nome de usuário já está em uso.")
    user = models.User(username=username, hashed_password=hash_password(payload.password), is_active=True, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    audit.record(db, "user_created", username=admin.username, target=user.username, detail={"papel": role}, ip=client_ip(request))
    return user


@router.post("/me/password", status_code=204)
def change_own_password(
    payload: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Qualquer usuário troca a própria senha, informando a atual (com o mesmo limite de tentativas do login)."""
    ip = client_ip(request)
    wait = ratelimit.retry_after(ip, user.username)
    if wait:
        raise HTTPException(
            status_code=429, detail=f"Muitas tentativas. Tente novamente em {wait} s.", headers={"Retry-After": str(wait)}
        )
    if not verify_password(payload.current_password, user.hashed_password):
        ratelimit.record_failure(ip, user.username)
        raise HTTPException(status_code=400, detail="A senha atual está incorreta.")
    ratelimit.clear(ip, user.username)
    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1  # derruba as outras sessões; esta continua com um token novo
    db.commit()
    audit.record(db, "user_updated", username=user.username, target=user.username,
                 detail={"senha_alterada_pelo_proprio_usuario": True}, ip=ip)
    out = Response(status_code=204)
    set_session_cookie(out, issue_session_token(user))
    return out


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    """Altera papel, situação (ativo/inativo) e/ou redefine a senha. A senha nunca vai para o log."""
    user = _get(db, user_id)
    changes: dict = {}
    was_active_admin = _is_active_admin(user)

    if payload.role is not None and payload.role != user.role:
        changes["papel"] = f"{user.role} → {_check_role(payload.role)}"
        user.role = payload.role
    if payload.is_active is not None and payload.is_active != user.is_active:
        if user.id == admin.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="Você não pode desativar a própria conta.")
        changes["ativo"] = f"{user.is_active} → {payload.is_active}"
        user.is_active = payload.is_active
    if was_active_admin and not _is_active_admin(user):
        other_admins = (
            db.query(models.User)
            .filter(models.User.role == ROLE_ADMIN, models.User.is_active == True, models.User.id != user.id)
            .count()
        )
        if other_admins < 1:
            db.rollback()
            raise HTTPException(status_code=409, detail=LAST_ADMIN)
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)
        user.token_version += 1  # as sessões abertas dessa conta deixam de valer
        changes["senha_redefinida"] = True

    if not changes:
        return user
    db.commit()
    db.refresh(user)
    audit.record(db, "user_updated", username=admin.username, target=user.username, detail=changes, ip=client_ip(request))
    if user.id == admin.id and payload.password is not None:
        set_session_cookie(response, issue_session_token(user))  # o admin não se desloga ao redefinir a própria senha
    return user


@router.delete("/{user_id}", status_code=204)
def delete_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    user = _get(db, user_id)
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Você não pode excluir a própria conta.")
    if _is_active_admin(user) and active_admins(db) <= 1:
        raise HTTPException(status_code=409, detail=LAST_ADMIN)
    name = user.username
    db.query(models.Favorite).filter(models.Favorite.user_id == user.id).delete()
    db.query(models.TrackPlay).filter(models.TrackPlay.user_id == user.id).delete()
    db.delete(user)
    db.commit()
    audit.record(db, "user_deleted", username=admin.username, target=name, ip=client_ip(request))
    return Response(status_code=204)
