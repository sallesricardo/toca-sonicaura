import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app import models

router = APIRouter(prefix="/stream", tags=["stream"])

MIME_TYPES = {
    "mp3": "audio/mpeg",
    "flac": "audio/flac",
    "ogg": "audio/ogg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
}


@router.get("/{track_id}")
def stream_track(
    track_id: int,
    db: Session = Depends(get_db),
    range: str = Header(None),  # Header HTTP Range
):
    track = (
        db.query(models.Track)
        .filter(models.Track.id == track_id, models.Track.is_deleted == False)
        .first()
    )
    if not track:
        raise HTTPException(status_code=404, detail="Música não encontrada")

    settings = get_settings()
    music_dir = os.path.abspath(settings.MUSIC_DIR)

    # Suporta caminhos relativos ao MUSIC_DIR ou absolutos
    if os.path.isabs(track.caminho_arquivo):
        full_path = track.caminho_arquivo
    else:
        full_path = os.path.join(music_dir, track.caminho_arquivo)

    # Defesa em profundidade: só servimos arquivos de áudio, nunca um arquivo qualquer do disco
    if Path(full_path).suffix.lstrip(".").lower() not in MIME_TYPES:
        raise HTTPException(status_code=404, detail="Formato de áudio não suportado")

    if not os.path.isfile(full_path):
        raise HTTPException(
            status_code=404,
            detail=f"Arquivo de áudio não encontrado no disco: {track.caminho_arquivo}",
        )

    ext = Path(full_path).suffix.lstrip(".").lower()
    media_type = MIME_TYPES.get(ext, "application/octet-stream")

    return FileResponse(
        path=full_path,
        media_type=media_type,
        filename=os.path.basename(full_path),
    )
