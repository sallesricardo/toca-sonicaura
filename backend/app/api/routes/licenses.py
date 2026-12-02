from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, permission_if_protected
from app.database import get_db
from app.schemas import LicenseCreate, LicenseRead, LicenseUpdate
from app.services import audit
from app.services.permissions import LIBRARY_MANAGE

router = APIRouter(prefix="/licenses", tags=["licenses"])

_manage = permission_if_protected(LIBRARY_MANAGE)


def _usage(db: Session) -> dict:
    return dict(
        db.query(models.Track.licenca_id, func.count(models.Track.id))
        .filter(models.Track.licenca_id.isnot(None), models.Track.is_deleted == False)
        .group_by(models.Track.licenca_id)
        .all()
    )


def _read(lic: models.License, usage: dict) -> LicenseRead:
    return LicenseRead(id=lic.id, codigo=lic.codigo, nome=lic.nome, url=lic.url,
                       texto_exibicao=lic.texto_exibicao, em_uso=usage.get(lic.id, 0))


def _get(db: Session, license_id: int) -> models.License:
    lic = db.get(models.License, license_id)
    if lic is None:
        raise HTTPException(status_code=404, detail="Licença não encontrada.")
    return lic


@router.get("", response_model=List[LicenseRead])
def list_licenses(db: Session = Depends(get_db)):
    usage = _usage(db)
    return [_read(lic, usage) for lic in db.query(models.License).order_by(models.License.codigo).all()]


@router.post("", response_model=LicenseRead, status_code=status.HTTP_201_CREATED)
def create_license(
    payload: LicenseCreate, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    codigo = payload.codigo.strip()
    if not codigo:
        raise HTTPException(status_code=422, detail="O código não pode ser vazio.")
    if db.query(models.License.id).filter(func.lower(models.License.codigo) == codigo.lower()).first():
        raise HTTPException(status_code=409, detail="Já existe uma licença com esse código.")
    lic = models.License(codigo=codigo, nome=payload.nome.strip(), url=payload.url,
                         texto_exibicao=(payload.texto_exibicao or "").strip() or None)
    db.add(lic)
    db.commit()
    db.refresh(lic)
    audit.record(db, "license_created", username=user.username if user else None, target=lic.codigo, ip=client_ip(request))
    return _read(lic, {})


@router.patch("/{license_id}", response_model=LicenseRead)
def update_license(
    license_id: int, payload: LicenseUpdate, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    lic = _get(db, license_id)
    changes = payload.model_dump(exclude_unset=True)
    if "nome" in changes:
        lic.nome = changes["nome"].strip()
    if "url" in changes:
        lic.url = changes["url"]
    if "texto_exibicao" in changes:
        lic.texto_exibicao = (changes["texto_exibicao"] or "").strip() or None
    db.commit()
    db.refresh(lic)
    if changes:
        audit.record(db, "license_updated", username=user.username if user else None, target=lic.codigo,
                     detail={"campos": sorted(changes)}, ip=client_ip(request))
    return _read(lic, _usage(db))


@router.delete("/{license_id}", status_code=204)
def delete_license(
    license_id: int, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    lic = _get(db, license_id)
    in_use = db.query(models.Track.id).filter(models.Track.licenca_id == lic.id).count()
    if in_use:
        raise HTTPException(status_code=409, detail=f"Licença em uso por {in_use} faixa(s). Troque a licença delas antes.")
    code = lic.codigo
    db.delete(lic)
    db.commit()
    audit.record(db, "license_deleted", username=user.username if user else None, target=code, ip=client_ip(request))
    return Response(status_code=204)
