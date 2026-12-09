"""Papéis e permissões. Por enquanto só existe a permissão de administrar usuários, e só o
papel `admin` a tem; novas permissões entram em PERMISSIONS sem mudar o resto do código."""
from typing import Optional

from sqlalchemy.orm import Session

from app import models

ROLE_ADMIN = "admin"
ROLE_USER = "user"
ROLES = (ROLE_ADMIN, ROLE_USER)

USERS_MANAGE = "users.manage"
AUDIT_MANAGE = "audit.manage"  # exportar e limpar o log de atividade; ver a atividade de todos
LIBRARY_MANAGE = "library.manage"  # lixeira, organizar e duplicatas
PODCASTS_MANAGE = "podcasts.manage"  # cadastrar, pausar, checar e remover podcasts

PERMISSIONS = {
    ROLE_ADMIN: frozenset({USERS_MANAGE, AUDIT_MANAGE, LIBRARY_MANAGE, PODCASTS_MANAGE}),
    ROLE_USER: frozenset(),
}


def has_permission(user: Optional[models.User], permission: str) -> bool:
    return bool(user and user.is_active and permission in PERMISSIONS.get(user.role, frozenset()))


def active_admins(db: Session) -> int:
    return (
        db.query(models.User)
        .filter(models.User.role == ROLE_ADMIN, models.User.is_active == True)
        .count()
    )


def ensure_admin(db: Session) -> Optional[str]:
    """Se há usuários mas nenhum administrador ativo, promove o mais antigo ativo.
    Devolve o nome promovido (ou None)."""
    if active_admins(db) > 0:
        return None
    first = (
        db.query(models.User).filter(models.User.is_active == True).order_by(models.User.id).first()
    )
    if first is None:
        return None
    first.role = ROLE_ADMIN
    db.commit()
    return first.username
