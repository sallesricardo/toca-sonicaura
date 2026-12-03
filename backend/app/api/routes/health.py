from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import registration_open
from app.config import get_settings
from app.database import get_db
from app.schemas import HealthRead
from app.services import fingerprint, lrclib, musicbrainz

router = APIRouter()


@router.get("/health", response_model=HealthRead, tags=["health"])
def health(db: Session = Depends(get_db)) -> HealthRead:
    return HealthRead(
        status="ok",
        service="toca-sonicaura",
        auth_required=get_settings().protected,
        login_required=get_settings().AUTH_REQUIRED,
        registration_open=registration_open(db),
        musicbrainz_enabled=get_settings().MUSICBRAINZ_ENABLED,
        lyrics_enabled=lrclib.enabled(),
        acoustid_enabled=musicbrainz.acoustid_enabled() and fingerprint.is_available(),
    )
