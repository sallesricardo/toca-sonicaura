from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class QueueSource(BaseModel):
    """Filtros da lista de onde a fila saiu; o modo aleatório sorteia entre as faixas que passam por eles."""

    model_config = ConfigDict(extra="forbid")

    q: Optional[str] = Field(None, max_length=200)
    artista_id: Optional[int] = None
    album_id: Optional[int] = None
    genero: Optional[str] = Field(None, max_length=100)
    ano: Optional[int] = None
    formato: Optional[str] = Field(None, max_length=20)
    favoritas: bool = False
    # fila "normal": a ordem da lista e onde ela parou (posição da próxima faixa a entrar na fila)
    sort: Optional[str] = Field(None, pattern="^(artista|titulo|album|ano|duracao|adicionada|tocadas|recentes)$")
    order: Optional[str] = Field(None, pattern="^(asc|desc)$")
    offset: Optional[int] = Field(None, ge=0)


class QueueState(BaseModel):
    """Fila de reprodução de quem está logado. `index` = -1 quando nenhuma faixa está selecionada."""

    model_config = ConfigDict(extra="forbid")

    ids: List[int] = Field(default_factory=list, max_length=1000)
    index: int = Field(-1, ge=-1)
    position: float = Field(0.0, ge=0)
    shuffle: bool = False
    repeat: str = Field("off", pattern="^(off|all|one)$")
    source: Optional[QueueSource] = None
