import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app.schemas import ScanRequest, ScanResponse
from app.services.scanner import scan_directory

router = APIRouter(prefix="/scan", tags=["scan"])


@router.post("", response_model=ScanResponse)
def trigger_scan(
    payload: Optional[ScanRequest] = None,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    target_dir = payload.music_dir if (payload and payload.music_dir) else settings.MUSIC_DIR

    # Normaliza caminho absoluto ou relativo
    if not os.path.isabs(target_dir):
        # Se for relativo, resolve a partir do diretório do projeto
        target_dir = os.path.abspath(target_dir)

    if not os.path.exists(target_dir):
        raise HTTPException(
            status_code=404,
            detail=f"Diretório de músicas não encontrado: {target_dir}",
        )

    try:
        result = scan_directory(db, target_dir)
        return result
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao escanear diretório: {str(e)}",
        )
