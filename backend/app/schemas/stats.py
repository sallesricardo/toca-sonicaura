from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class FormatStat(BaseModel):
    formato: str
    faixas: int
    bytes: int


class NameCount(BaseModel):
    nome: str
    faixas: int


class TableCount(BaseModel):
    tabela: str
    registros: int


class TopPlayed(BaseModel):
    track_id: int
    titulo: str
    artista: Optional[str] = None
    reproducoes: int


class LibraryStats(BaseModel):
    arquivos: int  # faixas ativas (não excluídas e com o arquivo no disco)
    ausentes: int  # sumiram do disco fora do app
    na_lixeira: int
    duplicadas: int  # marcadas como duplicata de outra e ainda não resolvidas
    bytes: int
    duracao_segundos: float
    bitrate_medio_kbps: Optional[int] = None
    artistas: int
    albuns: int
    albuns_com_capa: int
    generos: int
    com_licenca: int
    sem_licenca: int
    bloqueadas_para_edicao: int


class StorageStats(BaseModel):
    pasta_musicas_existe: bool
    lixeira_bytes: int
    lixeira_arquivos: int
    capas_bytes: int
    capas_arquivos: int
    banco_bytes: Optional[int] = None
    disco_total_bytes: Optional[int] = None
    disco_livre_bytes: Optional[int] = None


class DatabaseStats(BaseModel):
    motor: str  # sqlite | postgresql
    total_registros: int
    tabelas: List[TableCount]


class UsageStats(BaseModel):
    usuarios: int
    usuarios_ativos: int
    administradores: int
    reproducoes: int
    reproducoes_7_dias: int
    reproducoes_30_dias: int
    playlists: int
    favoritas: int
    letras_guardadas: int
    filas_salvas: int
    registros_de_auditoria: int


class LastScan(BaseModel):
    tipo: str
    estado: str
    iniciado_em: Optional[datetime] = None
    terminado_em: Optional[datetime] = None
    novos: int
    atualizados: int
    ausentes: int
    erros: int


class AdminStats(BaseModel):
    gerado_em: datetime
    biblioteca: LibraryStats
    formatos: List[FormatStat]
    decadas: List[NameCount]
    generos: List[NameCount]
    artistas: List[NameCount]
    armazenamento: StorageStats
    banco: DatabaseStats
    uso: UsageStats
    mais_tocadas: List[TopPlayed]
    ultimo_scan: Optional[LastScan] = None
