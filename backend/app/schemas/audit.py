from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: Optional[datetime] = None
    username: Optional[str] = None
    action: str
    target: Optional[str] = None
    detail: Optional[dict] = None
    ip: Optional[str] = None


class AuditPage(BaseModel):
    total: int
    items: List[AuditRead]


class AuditSummary(BaseModel):
    total: int
    oldest: Optional[datetime] = None
    newest: Optional[datetime] = None
    by_action: dict = {}
    play_retention_days: int
    retention_days: int


class AuditPurgeRequest(BaseModel):
    older_than_days: int = Field(ge=1, le=3650)
    scope: str = Field("plays", pattern="^(plays|all)$")  # só "começou a ouvir", ou tudo
    dry_run: bool = True  # por padrão só conta; a tela confirma antes de apagar


class AuditPurgeResult(BaseModel):
    plays: int
    others: int
    deleted: bool
