from typing import Optional, List
from pydantic import BaseModel


class ArtistSuggestion(BaseModel):
    id: int
    nome: str
    total_faixas: int


class AlbumSuggestion(BaseModel):
    id: int
    titulo: str
    artista_nome: Optional[str] = None
    total_faixas: int


class SuggestionsRead(BaseModel):
    artistas: List[ArtistSuggestion] = []
    albuns: List[AlbumSuggestion] = []


class ArtistListItem(BaseModel):
    id: int
    nome: str
    total_albuns: int
    total_faixas: int


class AlbumListItem(BaseModel):
    id: int
    titulo: str
    artista_nome: Optional[str] = None
    ano: Optional[int] = None
    total_faixas: int
    duracao_total: float
    has_cover: bool


class CountItem(BaseModel):
    valor: str
    total: int


class StatsRead(BaseModel):
    total_faixas: int
    total_artistas: int
    total_albuns: int
    duracao_total: float
    tamanho_total: int
    formatos: List[CountItem]
    generos: List[CountItem]
    anos: List[CountItem]
    grupos_duplicatas: int
    itens_lixeira: int
