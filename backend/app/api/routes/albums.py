import mimetypes

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.services.covers import resolve_cover_path

router = APIRouter(prefix="/albums", tags=["albums"])


@router.get("/{album_id}/cover")
def album_cover(album_id: int, db: Session = Depends(get_db)):
    """Capa do álbum servida do cache (ou da pasta, se for capa externa)."""
    album = db.get(models.Album, album_id)
    path = resolve_cover_path(album) if album else None
    if not path:
        raise HTTPException(status_code=404, detail="Capa não encontrada")
    media_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    # no-cache = sempre revalida (ETag), então uma capa nova aparece na hora
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "no-cache"})
