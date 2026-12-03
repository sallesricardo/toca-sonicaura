from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app import models
from app.database import get_db
from app.schemas import CreditItem, CreditLicense, CreditsRead

router = APIRouter(prefix="/credits", tags=["credits"])


@router.get("", response_model=CreditsRead)
def credits(db: Session = Depends(get_db)):
    """Créditos das faixas que têm licença (Título, Autor, Fonte, Licença), por artista e título.

    Algumas licenças (como as Creative Commons) exigem exibir essas informações junto da obra."""
    tracks = (
        db.query(models.Track)
        .outerjoin(models.Artist, models.Track.artista_id == models.Artist.id)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album), joinedload(models.Track.licenca))
        .filter(
            models.Track.licenca_id.isnot(None), models.Track.is_deleted == False, models.Track.is_missing == False
        )
        .order_by(models.Artist.nome, models.Track.titulo, models.Track.id)
        .all()
    )
    items = [
        CreditItem(
            track_id=t.id, titulo=t.titulo, autor=t.artista.nome if t.artista else None,
            album=t.album.titulo if t.album else None, fonte=t.url_origem,
            licenca=CreditLicense(codigo=t.licenca.codigo, nome=t.licenca.nome, url=t.licenca.url, texto_exibicao=t.licenca.texto_exibicao),
        )
        for t in tracks
    ]
    return CreditsRead(total=len(items), itens=items)
