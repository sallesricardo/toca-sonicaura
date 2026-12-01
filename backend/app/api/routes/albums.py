import mimetypes

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.api.deps import client_ip, require_user_if_protected
from app.services import audit
from app.services.covers import resolve_cover_path, save_cover_bytes, sniff_image

MAX_COVER_BYTES = 5 * 1024 * 1024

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


@router.put("/{album_id}/cover", status_code=204)
async def set_album_cover(
    album_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Troca a capa do álbum: corpo = a imagem (JPEG, PNG ou WebP, até 5 MB).

    Só mexe no cache de capas do app; os arquivos de música e a pasta não são tocados, e um
    novo scan não sobrescreve a capa escolhida.
    """
    album = db.get(models.Album, album_id)
    if not album:
        raise HTTPException(status_code=404, detail="Álbum não encontrado")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_COVER_BYTES:
        raise HTTPException(status_code=413, detail="Imagem grande demais (máximo 5 MB).")
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_COVER_BYTES:
            raise HTTPException(status_code=413, detail="Imagem grande demais (máximo 5 MB).")
    ext = sniff_image(data)
    if not ext:
        raise HTTPException(status_code=422, detail="Use uma imagem JPEG, PNG ou WebP.")
    album.capa_caminho = save_cover_bytes(data, ext)
    album.capa_verificada = True
    db.commit()
    audit.record(db, "cover_updated", username=user.username if user else None,
                 target=f"#{album_id} {album.titulo}", ip=client_ip(request))
    return Response(status_code=204)


@router.delete("/{album_id}/cover", status_code=204)
def remove_album_cover(
    album_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Remove a capa: o próximo scan volta a procurar a embutida ou a da pasta."""
    album = db.get(models.Album, album_id)
    if not album:
        raise HTTPException(status_code=404, detail="Álbum não encontrado")
    album.capa_caminho = None
    album.capa_verificada = False
    db.commit()
    audit.record(db, "cover_removed", username=user.username if user else None,
                 target=f"#{album_id} {album.titulo}", ip=client_ip(request))
    return Response(status_code=204)
