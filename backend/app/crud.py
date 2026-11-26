from typing import Optional
from sqlalchemy.orm import Session
from app import models


def get_track(db: Session, track_id: int, include_deleted: bool = False) -> Optional[models.Track]:
    query = db.query(models.Track).filter(models.Track.id == track_id)
    if not include_deleted:
        query = query.filter(models.Track.is_deleted == False)
    return query.first()


def get_tracks(db: Session, skip: int = 0, limit: int = 100, include_deleted: bool = False):
    query = db.query(models.Track)
    if not include_deleted:
        query = query.filter(models.Track.is_deleted == False)
    return query.offset(skip).limit(limit).all()


def create_track(db: Session, track_in) -> models.Track:
    data = track_in.model_dump(exclude_unset=True) if hasattr(track_in, "model_dump") else track_in.dict(exclude_unset=True)
    db_track = models.Track(**data)
    db.add(db_track)
    db.commit()
    db.refresh(db_track)
    return db_track


def update_track(db: Session, track_id: int, track_in) -> Optional[models.Track]:
    db_track = get_track(db, track_id)
    if not db_track:
        return None
    data = track_in.model_dump(exclude_unset=True) if hasattr(track_in, "model_dump") else track_in.dict(exclude_unset=True)
    for field, value in data.items():
        setattr(db_track, field, value)
    db.commit()
    db.refresh(db_track)
    return db_track


def soft_delete_track(db: Session, track_id: int) -> Optional[models.Track]:
    db_track = get_track(db, track_id)
    if not db_track:
        return None
    db_track.is_deleted = True
    db.commit()
    db.refresh(db_track)
    return db_track
