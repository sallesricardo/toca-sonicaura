from typing import Optional, List
from pydantic import BaseModel, Field


class OrganizeRequest(BaseModel):
    template: Optional[str] = Field(None, max_length=500)
    # Obrigatório com dry_run=false: o plan_hash devolvido pela pré-visualização
    plan_hash: Optional[str] = None


class OrganizeMove(BaseModel):
    track_id: int
    titulo: str
    de: str
    para: str
    status: str  # move | conflict
    motivo: Optional[str] = None


class OrganizeResult(BaseModel):
    dry_run: bool
    template: str
    plan_hash: str
    total: int
    to_move: int
    unchanged: int
    conflicts: int
    external: int  # faixas fora do MUSIC_DIR (não são mexidas)
    moves: List[OrganizeMove]  # só as que mudam ou conflitam
    executed: bool = False
    moved: int = 0
