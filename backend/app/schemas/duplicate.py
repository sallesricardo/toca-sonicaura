from enum import Enum
from typing import Optional, List
from pydantic import BaseModel
from app.schemas.track import TrackRead


class DuplicateGroup(BaseModel):
    original: TrackRead  # faixa recomendada (melhor qualidade)
    duplicates: List[TrackRead]


class ResolveAction(str, Enum):
    keep = "keep"  # mantém a recomendada, duplicata vai para a lixeira
    invert = "invert"  # mantém a duplicata, a recomendada vai para a lixeira
    ignore = "ignore"  # falso positivo: mantém ambas


class ResolveRequest(BaseModel):
    action: ResolveAction


class ResolveResult(BaseModel):
    action: ResolveAction
    kept_track_id: Optional[int] = None
    trashed_track_id: Optional[int] = None
