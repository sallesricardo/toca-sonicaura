"""Regras de faixa que não dependem de HTTP: busca por id e dados de catálogo (licença/origem)."""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app import models


class UnknownLicenseError(ValueError):
    """`licenca_id` não existe."""


def get_track(db: Session, track_id: int, include_deleted: bool = False) -> Optional[models.Track]:
    query = db.query(models.Track).filter(models.Track.id == track_id)
    if not include_deleted:
        query = query.filter(models.Track.is_deleted == False)
    return query.first()


def apply_license_changes(db: Session, track: models.Track, changes: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica licença, link de origem e flag `editavel` (só catálogo; nada vai para o arquivo de áudio).

    Devolve o resumo do que mudou, para a auditoria. Levanta `UnknownLicenseError` sem alterar nada."""
    detail: Dict[str, Any] = {}
    if "licenca_id" in changes:
        lid = changes["licenca_id"]
        lic = db.get(models.License, lid) if lid is not None else None
        if lid is not None and lic is None:
            raise UnknownLicenseError("Licença inexistente.")
        track.licenca_id = lid
        detail["licenca"] = lic.codigo if lic else None
    if "url_origem" in changes:
        track.url_origem = changes["url_origem"]
        detail["url_origem"] = changes["url_origem"]
    if "editavel" in changes:
        track.editavel = changes["editavel"]
        detail["editavel"] = changes["editavel"]
    db.commit()
    db.refresh(track)
    return detail
