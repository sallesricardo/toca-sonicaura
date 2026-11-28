"""Registro de auditoria: nunca derruba a operação principal se falhar."""
import json
import logging
from typing import Any, Dict, Optional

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
