from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class TrashItemRead(BaseModel):
    id: int  # id do item da lixeira (usado em /api/trash/{id})
    track_id: int
    titulo: str
    artista_nome: Optional[str] = None
    album_titulo: Optional[str] = None
    formato: Optional[str] = None
    tamanho_bytes: Optional[int] = None
    caminho_original: str
    data_exclusao: datetime
    arquivo_na_lixeira: bool  # False se o arquivo sumiu da pasta da lixeira


class RestoreResult(BaseModel):
    track_id: int
    caminho_arquivo: str
    renomeado: bool  # o caminho original estava ocupado e foi usado outro nome
