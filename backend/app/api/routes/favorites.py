from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app import models
from app.api.deps import get_current_user
from app.database import get_db

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("/ids", response_model=List[int])
def favorite_ids(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Ids das faixas favoritas de quem está logado (visíveis na biblioteca)."""
    rows = (
        db.query(models.Favorite.track_id)
        .join(models.Track, models.Track.id == models.Favorite.track_id)
        .filter(
            models.Favorite.user_id == user.id,
            models.Track.is_deleted == False,
            models.Track.is_missing == False,
        )
        .order_by(models.Favorite.created_at.desc(), models.Favorite.id.desc())
        .all()
    )
    return [r[0] for r in rows]


@router.put("/{track_id}", status_code=204)
def add_favorite(track_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Marca como favorita (repetir não faz mal)."""
    track = db.get(models.Track, track_id)
    if track is None or track.is_deleted:
        raise HTTPException(status_code=404, detail="Faixa não encontrada.")
    exists = (
        db.query(models.Favorite.id)
        .filter(models.Favorite.user_id == user.id, models.Favorite.track_id == track_id)
        .first()
    )
    if not exists:
        db.add(models.Favorite(user_id=user.id, track_id=track_id))
        db.commit()
    return Response(status_code=204)


@router.delete("/{track_id}", status_code=204)
def remove_favorite(track_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    db.query(models.Favorite).filter(
        models.Favorite.user_id == user.id, models.Favorite.track_id == track_id
    ).delete()
    db.commit()
    return Response(status_code=204)
