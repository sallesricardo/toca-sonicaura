from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ScanRequest(BaseModel):
    music_dir: Optional[str] = None


class ScanStatus(BaseModel):
    id: Optional[str] = None
    state: str  # idle | running | completed | failed
    music_dir: Optional[str] = None
    total: int = 0
    processed: int = 0
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    missing: int = 0
    error_count: int = 0
    errors: List[str] = []
    current_file: Optional[str] = None
    kind: str = "scan"  # scan | detect | licenses
    phase: Optional[str] = None  # scan | duplicates
    scanned: int = 0  # arquivos de áudio encontrados no scan
    duplicate_groups: int = 0
    duplicate_tracks: int = 0
    fingerprint_enabled: bool = False
    fatal_error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class HealthRead(BaseModel):
    status: str
    service: str
    auth_required: bool = False
    login_required: bool = False  # a tela de login vem antes de tudo
    registration_open: bool = True
    lyrics_enabled: bool = False  # "Letra" no menu da faixa (LRCLIB)
    acoustid_enabled: bool = False  # identificação pelo som (precisa do MusicBrainz, da chave e do fpcalc)
    musicbrainz_enabled: bool = False  # o app oferece "Buscar no MusicBrainz" (só admin vê)
