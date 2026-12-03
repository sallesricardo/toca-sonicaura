from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class LyricsRead(BaseModel):
    disponivel: bool
    plain: Optional[str] = None
    synced: Optional[str] = None
    instrumental: bool = False
    fonte: Optional[str] = None
    atualizado_em: Optional[datetime] = None
