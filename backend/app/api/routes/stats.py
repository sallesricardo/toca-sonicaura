from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.api.deps import permission_if_protected
from app.database import get_db
from app.schemas import AdminStats
from app.services import stats
from app.services.permissions import LIBRARY_MANAGE

router = APIRouter(prefix="/admin/stats", tags=["stats"])


@router.get("", response_model=AdminStats)
def get_stats(db: Session = Depends(get_db), _user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE))):
    """Números da biblioteca, do disco e do banco. Só administradores; só leitura."""
    return stats.collect(db)
