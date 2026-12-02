from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, get_current_user, require_permission
from app.database import get_db
from app.schemas import AdminUserCreate, AdminUserUpdate, PasswordChange, UserListItem, UserRead
from app.services import audit, ratelimit
from app.services import users as svc
from app.services.auth import issue_session_token, set_session_cookie
from app.services.permissions import USERS_MANAGE

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=List[UserListItem])
def list_users(
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    """Usuários com a última atividade conhecida (uma estimativa, a partir do log de atividade)."""
    return svc.list_with_last_activity(db)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_permission(USERS_MANAGE)),
):
    user = svc.create_user(db, payload)
    audit.record(db, "user_created", username=admin.username, target=user.username, detail={"papel": user.role}, ip=client_ip(request))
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
    try:
        svc.change_own_password(db, user, payload.current_password, payload.new_password)
    except svc.WrongPassword:
        ratelimit.record_failure(ip, user.username)
        raise
    ratelimit.clear(ip, user.username)
    audit.record(db, "user_updated", username=user.username, target=user.username,
                 detail={"senha_alterada_pelo_proprio_usuario": True}, ip=ip)
    out = Response(status_code=204)
    set_session_cookie(out, issue_session_token(user))  # as outras sessões caem; esta continua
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
    user = svc.get_user(db, user_id)
    changes = svc.admin_update(db, user, admin, payload)
    if not changes:
        return user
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
    user = svc.get_user(db, user_id)
    name = user.username
    svc.delete_user(db, user, admin)
    audit.record(db, "user_deleted", username=admin.username, target=name, ip=client_ip(request))
    return Response(status_code=204)
