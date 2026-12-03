from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class MusicBrainzCandidate(BaseModel):
    recording_id: str
    release_id: Optional[str] = None
    score: int = 0
    titulo: Optional[str] = None
    artista: Optional[str] = None
    album: Optional[str] = None
    ano: Optional[int] = None
    numero_faixa: Optional[int] = None
    genero: Optional[str] = None
    duracao_segundos: Optional[float] = None


class MusicBrainzSearchResult(BaseModel):
    candidatos: List[MusicBrainzCandidate]


class MusicBrainzCoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    release_id: str
