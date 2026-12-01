import csv
import io
import json
from datetime import datetime, timezone
from typing import Iterator, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, require_permission, require_user_if_protected
from app.database import get_db
from app.config import get_settings
from app.schemas import AuditPage, AuditPurgeRequest, AuditPurgeResult, AuditRead, AuditSummary
from app.services import audit as audit_service
from app.services.permissions import AUDIT_MANAGE, has_permission

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditPage)
def list_audit(
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
    action: Optional[str] = Query(None, description="Filtra por ação (ex.: login_failed)"),
    q: Optional[str] = Query(None, description="Busca em usuário, alvo e IP"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """Log de atividade, do mais recente para o mais antigo. Administradores veem tudo; os demais
    usuários veem apenas as próprias ações."""
    query = db.query(models.AuditLog)
    if get_settings().protected and not has_permission(user, AUDIT_MANAGE):
        query = query.filter(models.AuditLog.username == user.username)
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


def _filtered(db: Session, action: Optional[str], q: Optional[str]):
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
    return query


def _utc(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_cell(value: Optional[str]) -> str:
    """Planilhas executam células que começam com = + - @ (injeção de fórmula): neutraliza."""
    text = value or ""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/summary", response_model=AuditSummary)
def audit_summary(
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_permission(AUDIT_MANAGE)),
):
    """Tamanho do log e prazos de retenção em vigor (só administradores)."""
    s = get_settings()
    return AuditSummary(
        **audit_service.summary(db),
        play_retention_days=s.AUDIT_PLAY_RETENTION_DAYS,
        retention_days=s.AUDIT_RETENTION_DAYS,
    )


@router.get("/export")
def export_audit(
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_permission(AUDIT_MANAGE)),
    formato: str = Query("csv", pattern="^(csv|json)$"),
    action: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
):
    """Baixa o log (com os mesmos filtros da lista) em CSV (abre no Excel) ou JSON, do mais antigo ao mais novo."""
    query = _filtered(db, action, q).order_by(models.AuditLog.created_at, models.AuditLog.id)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    def rows() -> Iterator[models.AuditLog]:
        yield from query.yield_per(1000)

    def csv_stream() -> Iterator[str]:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "data_hora_utc", "usuario", "acao", "alvo", "detalhe", "ip"])
        yield "\ufeff" + buf.getvalue()  # BOM: o Excel reconhece UTF-8
        for r in rows():
            buf.seek(0), buf.truncate()
            w.writerow([r.id, _utc(r.created_at), _safe_cell(r.username), r.action, _safe_cell(r.target), _safe_cell(r.detail), r.ip or ""])
            yield buf.getvalue()

    def json_stream() -> Iterator[str]:
        yield "["
        first = True
        for r in rows():
            item = {"id": r.id, "data_hora_utc": _utc(r.created_at), "usuario": r.username, "acao": r.action,
                    "alvo": r.target, "detalhe": json.loads(r.detail) if r.detail else None, "ip": r.ip}
            yield ("" if first else ",") + json.dumps(item, ensure_ascii=False)
            first = False
        yield "]"

    csv_mode = formato == "csv"
    return StreamingResponse(
        csv_stream() if csv_mode else json_stream(),
        media_type="text/csv; charset=utf-8" if csv_mode else "application/json",
        headers={"Content-Disposition": f'attachment; filename="atividade-{stamp}.{formato}"'},
    )


@router.post("/purge", response_model=AuditPurgeResult)
def purge_audit(
    payload: AuditPurgeRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_permission(AUDIT_MANAGE)),
):
    """Apaga registros antigos. `dry_run` (padrão) só conta quantos seriam apagados."""
    days = payload.older_than_days
    found = audit_service.purge(db, days, days if payload.scope == "all" else 0, dry_run=payload.dry_run)
    if not payload.dry_run and (found["plays"] or found["others"]):
        audit_service.record(
            db, "audit_purged", username=admin.username, target=f"mais antigos que {days} dia(s)",
            detail={"escopo": payload.scope, "faixas_tocadas": found["plays"], "outros": found["others"]},
            ip=client_ip(request),
        )
    return AuditPurgeResult(plays=found["plays"], others=found["others"], deleted=not payload.dry_run)
