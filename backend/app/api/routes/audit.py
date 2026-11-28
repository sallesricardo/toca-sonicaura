import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_user_if_protected
from app.database import get_db
from app.schemas import AuditPage, AuditRead

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditPage)
def list_audit(
    db: Session = Depends(get_db),
    _user: Optional[models.User] = Depends(require_user_if_protected),
    action: Optional[str] = Query(None, description="Filtra por ação (ex.: login_failed)"),
    q: Optional[str] = Query(None, description="Busca em usuário, alvo e IP"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """Log de logins e ações administrativas, do mais recente para o mais antigo."""
    query = db.query(models.AuditLog)
    if action:
        query = query.filter(models.AuditLog.action == action)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                models.AuditLog.username.ilike(like),
                models.AuditLog.target.ilike(like),
                models.AuditLog.ip.ilike(like),
            )
        )
    total = query.count()
    rows = (
        query.order_by(models.AuditLog.created_at.desc(), models.AuditLog.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    items = []
    for r in rows:
        detail = None
        if r.detail:
            try:
                detail = json.loads(r.detail)
            except ValueError:
                detail = {"raw": r.detail}
        items.append(AuditRead(id=r.id, created_at=r.created_at, username=r.username,
                               action=r.action, target=r.target, detail=detail, ip=r.ip))
    return AuditPage(total=total, items=items)
