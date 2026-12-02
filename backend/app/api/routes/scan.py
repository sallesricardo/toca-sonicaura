import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request

from app import models
from app.api.deps import client_ip, permission_if_protected
from app.config import get_settings
from app.services import audit
from app.services.permissions import LIBRARY_MANAGE
from app.schemas import ScanRequest, ScanStatus
from app.services.scan_manager import scan_state, start_scan

router = APIRouter(prefix="/scan", tags=["scan"])


def _inside(path: str, root: str) -> bool:
    """`path` é `root` ou está dentro dele (resolvendo links simbólicos e `..`)."""
    path, root = os.path.realpath(path), os.path.realpath(root)
    return os.path.commonpath([path, root]) == root


@router.post("", response_model=ScanStatus, status_code=202)
def trigger_scan(
    request: Request,
    payload: Optional[ScanRequest] = None,
    user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Inicia o scan em segundo plano e responde na hora com o id da tarefa.

    Acompanhe o progresso em `GET /api/scan/status`.
    """
    settings = get_settings()
    target_dir = (
        payload.music_dir if (payload and payload.music_dir) else settings.MUSIC_DIR
    )
    target_dir = os.path.abspath(target_dir)

    if not settings.ALLOW_SCAN_OUTSIDE_MUSIC_DIR and not _inside(target_dir, settings.MUSIC_DIR):
        raise HTTPException(
            status_code=403,
            detail="Só é permitido escanear MUSIC_DIR (ou uma subpasta dela).",
        )

    if not os.path.isdir(target_dir):
        raise HTTPException(
            status_code=404,
            detail=f"Diretório de músicas não encontrado: {target_dir}",
        )

    actor = user.username if user else None
    if not start_scan(target_dir, actor=actor):
        raise HTTPException(status_code=409, detail="Já existe um scan em andamento.")
    audit.record(None, "scan_started", username=actor, target=target_dir, ip=client_ip(request))
    return scan_state.snapshot()


@router.post("/licenses", response_model=ScanStatus, status_code=202)
def reread_license_tags(
    request: Request,
    user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Relê a licença e a origem declaradas nas tags de todas as faixas, sem reescanear o resto
    (útil para a biblioteca que já estava indexada). Não troca licença já definida."""
    actor = user.username if user else None
    if not start_scan(os.path.abspath(get_settings().MUSIC_DIR), kind="licenses", actor=actor):
        raise HTTPException(status_code=409, detail="Já existe um scan em andamento.")
    return scan_state.snapshot()


@router.get("/status", response_model=ScanStatus)
def scan_status():
    """Progresso do scan atual (ou resultado do último; `idle` se nunca rodou)."""
    return scan_state.snapshot()
