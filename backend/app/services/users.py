"""Regras de contas (sem HTTP): criação, papéis, ativação, senha e exclusão."""
from typing import Any, Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.schemas import AdminUserCreate, AdminUserUpdate, UserListItem
from app.services.auth import hash_password, verify_password
from app.services.errors import Conflict, DomainError, Invalid, NotFound
from app.services.permissions import ROLE_ADMIN, ROLES, active_admins

LAST_ADMIN = "Deve existir pelo menos um administrador ativo."


class WrongPassword(DomainError):
    """A senha atual informada não confere."""


def get_user(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise NotFound("Usuário não encontrado.")
    return user


def _check_role(role: str) -> str:
    if role not in ROLES:
        raise Invalid(f"Papel inválido. Use: {', '.join(ROLES)}.")
    return role


def _is_active_admin(u: models.User) -> bool:
    return u.is_active and u.role == ROLE_ADMIN


def list_with_last_activity(db: Session) -> List[UserListItem]:
    """Usuários com a última atividade conhecida (do log: logins, reproduções, edições…).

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


def create_user(db: Session, payload: AdminUserCreate) -> models.User:
    username = payload.username.strip()
    if not username:
        raise Invalid("Nome de usuário não pode ser vazio.")
    role = _check_role(payload.role)
    if db.query(models.User.id).filter(func.lower(models.User.username) == username.lower()).first():
        raise Conflict("Nome de usuário já está em uso.")
    user = models.User(username=username, hashed_password=hash_password(payload.password), is_active=True, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def change_own_password(db: Session, user: models.User, current: str, new: str) -> None:
    """Exige a senha atual. Derruba as outras sessões (a atual recebe um token novo na rota)."""
    if not verify_password(current, user.hashed_password):
        raise WrongPassword("A senha atual está incorreta.")
    user.hashed_password = hash_password(new)
    user.token_version += 1
    db.commit()


def admin_update(db: Session, user: models.User, admin: models.User, payload: AdminUserUpdate) -> Dict[str, Any]:
    """Altera papel, situação e/ou redefine a senha. Devolve o resumo do que mudou (sem a senha)."""
    changes: Dict[str, Any] = {}
    was_active_admin = _is_active_admin(user)

    if payload.role is not None and payload.role != user.role:
        changes["papel"] = f"{user.role} → {_check_role(payload.role)}"
        user.role = payload.role
    if payload.is_active is not None and payload.is_active != user.is_active:
        if user.id == admin.id and not payload.is_active:
            raise DomainError("Você não pode desativar a própria conta.")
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
            raise Conflict(LAST_ADMIN)
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)
        user.token_version += 1  # as sessões abertas dessa conta deixam de valer
        changes["senha_redefinida"] = True

    if changes:
        db.commit()
        db.refresh(user)
    return changes


def delete_user(db: Session, user: models.User, admin: models.User) -> None:
    if user.id == admin.id:
        raise DomainError("Você não pode excluir a própria conta.")
    if _is_active_admin(user) and active_admins(db) <= 1:
        raise Conflict(LAST_ADMIN)
    db.query(models.Favorite).filter(models.Favorite.user_id == user.id).delete()
    db.query(models.TrackPlay).filter(models.TrackPlay.user_id == user.id).delete()
    db.query(models.UserQueue).filter(models.UserQueue.user_id == user.id).delete()
    db.delete(user)
    db.commit()
