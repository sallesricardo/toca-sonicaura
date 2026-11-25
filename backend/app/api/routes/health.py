from fastapi import APIRouter
from app.schemas import HealthRead

router = APIRouter()


@router.get("/health", response_model=HealthRead, tags=["health"])
def health() -> HealthRead:
    return HealthRead(status="ok", service="toca-sonicaura")
