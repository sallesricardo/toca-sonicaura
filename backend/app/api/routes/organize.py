from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, permission_if_protected
from app.config import get_settings
from app.services import audit
from app.database import get_db
from app.schemas import OrganizeMove, OrganizeRequest, OrganizeResult
from app.services.organizer import OrganizeError, Plan, TemplateError, build_plan, execute_plan
from app.services.scan_manager import scan_state

from app.services.permissions import LIBRARY_MANAGE

router = APIRouter(prefix="/organize", tags=["organize"])


def _result(plan: Plan, dry_run: bool, moved: int = 0) -> OrganizeResult:
    return OrganizeResult(
        dry_run=dry_run,
        template=plan.template,
        plan_hash=plan.hash,
        total=plan.total,
        to_move=plan.to_move,
        unchanged=plan.unchanged,
        conflicts=plan.conflicts,
        external=plan.external,
        moves=[
            OrganizeMove(track_id=m.track_id, titulo=m.titulo, de=m.de, para=m.para, status=m.status, motivo=m.motivo)
            for m in plan.moves
        ],
        executed=not dry_run,
        moved=moved,
    )


@router.post("", response_model=OrganizeResult)
def organize(
    request: Request,
    body: Optional[OrganizeRequest] = None,
    dry_run: bool = Query(True, description="true = só simula (padrão). false = executa."),
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Organiza os arquivos da biblioteca segundo um template de pastas/nomes.

    Fluxo obrigatório: 1) `dry_run=true` devolve a pré-visualização e um `plan_hash`;
    2) `dry_run=false` com esse `plan_hash` executa. Se a biblioteca ou o disco mudaram
    desde a pré-visualização, a execução é recusada (409). Nunca sobrescreve arquivos:
    faixas em conflito ficam onde estão.
    """
    if scan_state.snapshot()["state"] == "running":
        raise HTTPException(status_code=409, detail="Há um scan em andamento. Aguarde terminar.")

    template = (body.template if body and body.template else get_settings().ORGANIZE_TEMPLATE)
    try:
        plan = build_plan(db, template)
    except TemplateError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if dry_run:
        return _result(plan, dry_run=True)

    if not body or not body.plan_hash:
        raise HTTPException(
            status_code=400,
            detail="Pré-visualização obrigatória: chame com dry_run=true e envie o plan_hash recebido.",
        )
    if body.plan_hash != plan.hash:
        raise HTTPException(
            status_code=409,
            detail="A biblioteca ou os arquivos mudaram desde a pré-visualização. Gere uma nova.",
        )
    try:
        moved = execute_plan(db, plan)
    except OrganizeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    audit.record(db, "organize_executed", username=user.username if user else None, target=template, detail={"movidas": moved}, ip=client_ip(request))
    return _result(plan, dry_run=False, moved=moved)
