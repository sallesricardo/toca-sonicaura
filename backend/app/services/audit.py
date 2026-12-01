"""Registro de auditoria: nunca derruba a operação principal se falhar."""
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.database import SessionLocal

log = logging.getLogger(__name__)


def record(
    db: Optional[Session],
    action: str,
    username: Optional[str] = None,
    target: Optional[str] = None,
    detail: Optional[Dict[str, Any]] = None,
    ip: Optional[str] = None,
) -> None:
    """Grava uma entrada. Usa sessão própria para não interferir na transação do chamador."""
    session = SessionLocal()
    try:
        session.add(
            models.AuditLog(
                action=action,
                username=username,
                target=(target or None) and target[:500],
                detail=json.dumps(detail, ensure_ascii=False, default=str) if detail else None,
                ip=ip,
            )
        )
        session.commit()
    except Exception:  # auditoria é best-effort
        session.rollback()
        log.exception("Falha ao gravar auditoria (%s)", action)
    finally:
        session.close()


PLAY_ACTION = "track_played"
RETENTION_INTERVAL_SECONDS = 24 * 3600


def purge(db: Session, play_days: int, other_days: int, dry_run: bool = False) -> Dict[str, int]:
    """Apaga registros mais antigos que o prazo (0 = não mexe nessa classe).

    Duas classes: "começou a ouvir" (`track_played`) e todo o resto. Devolve quantos casaram
    (`plays`, `others`); com `dry_run` não apaga nada.
    """
    now = datetime.now(timezone.utc)
    out = {"plays": 0, "others": 0}
    for key, days, cond in (
        ("plays", play_days, models.AuditLog.action == PLAY_ACTION),
        ("others", other_days, models.AuditLog.action != PLAY_ACTION),
    ):
        if days <= 0:
            continue
        q = db.query(models.AuditLog).filter(cond, models.AuditLog.created_at < now - timedelta(days=days))
        out[key] = q.count()
        if out[key] and not dry_run:
            q.delete(synchronize_session=False)
    if not dry_run:
        db.commit()
    return out


def summary(db: Session) -> Dict[str, Any]:
    total = db.query(func.count(models.AuditLog.id)).scalar() or 0
    oldest, newest = db.query(func.min(models.AuditLog.created_at), func.max(models.AuditLog.created_at)).one()
    by_action = dict(
        db.query(models.AuditLog.action, func.count(models.AuditLog.id)).group_by(models.AuditLog.action).all()
    )
    return {"total": total, "oldest": oldest, "newest": newest, "by_action": by_action}


def run_retention() -> Dict[str, int]:
    """Aplica os prazos configurados. Se apagou algo, deixa um registro `audit_purged`."""
    from app.config import get_settings

    s = get_settings()
    session = SessionLocal()
    try:
        deleted = purge(session, s.AUDIT_PLAY_RETENTION_DAYS, s.AUDIT_RETENTION_DAYS)
    except Exception:
        session.rollback()
        log.exception("Falha ao aplicar a retenção da auditoria")
        return {"plays": 0, "others": 0}
    finally:
        session.close()
    if deleted["plays"] or deleted["others"]:
        record(
            None, "audit_purged", target="retenção automática",
            detail={"faixas_tocadas": deleted["plays"], "outros": deleted["others"],
                    "prazo_tocadas_dias": s.AUDIT_PLAY_RETENTION_DAYS, "prazo_outros_dias": s.AUDIT_RETENTION_DAYS},
        )
    return deleted


def start_retention_thread() -> threading.Event:
    """Roda a retenção ao subir e depois uma vez por dia. Devolve o evento que a encerra."""
    stop = threading.Event()

    def loop() -> None:
        while True:
            run_retention()
            if stop.wait(RETENTION_INTERVAL_SECONDS):
                return

    threading.Thread(target=loop, name="audit-retention", daemon=True).start()
    return stop
