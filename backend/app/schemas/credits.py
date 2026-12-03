from typing import List, Optional

from pydantic import BaseModel


class CreditLicense(BaseModel):
    codigo: str
    nome: str
    url: Optional[str] = None
    texto_exibicao: Optional[str] = None


class CreditItem(BaseModel):
    """Atribuição no formato TASL: Título, Autor, Fonte (origem) e Licença."""

    track_id: int
    titulo: str
    autor: Optional[str] = None
    album: Optional[str] = None
    fonte: Optional[str] = None
    licenca: CreditLicense


class CreditsRead(BaseModel):
    total: int
    itens: List[CreditItem]
