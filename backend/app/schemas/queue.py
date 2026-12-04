from typing import List

from pydantic import BaseModel, ConfigDict, Field


class QueueState(BaseModel):
    """Fila de reprodução de quem está logado. `index` = -1 quando nenhuma faixa está selecionada."""

    model_config = ConfigDict(extra="forbid")

    ids: List[int] = Field(default_factory=list, max_length=1000)
    index: int = Field(-1, ge=-1)
    position: float = Field(0.0, ge=0)
    shuffle: bool = False
    repeat: str = Field("off", pattern="^(off|all|one)$")
