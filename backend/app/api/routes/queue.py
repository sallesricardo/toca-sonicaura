from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.api.deps import get_current_user
from app.database import get_db
from app.schemas import QueueState

router = APIRouter(prefix="/queue", tags=["queue"])


@router.get("", response_model=QueueState)
def get_queue(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """A fila salva de quem está logado (vazia se nunca salvou). Os ids são devolvidos como foram
    gravados: quem restaura descarta as faixas que já não existem."""
    row = db.get(models.UserQueue, user.id)
    if row is None:
        return QueueState()
    return QueueState(ids=list(row.items or []), index=row.current_index, position=row.position,
                      shuffle=row.shuffle, repeat=row.repeat, source=row.source)


@router.put("", response_model=QueueState)
def put_queue(body: QueueState, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Substitui a fila de quem está logado (a última gravação vence). Não vai para a auditoria:
    muda o tempo todo e não é uma ação administrativa."""
    ids = list(body.ids)
    index = body.index if body.index < len(ids) else -1
    row = db.get(models.UserQueue, user.id)
    if row is None:
        row = models.UserQueue(user_id=user.id)
        db.add(row)
    row.items, row.current_index, row.position = ids, index, body.position
    row.shuffle, row.repeat = body.shuffle, body.repeat
    row.source = body.source.model_dump(exclude_none=True) if body.source else None
    db.commit()
    return QueueState(ids=ids, index=index, position=row.position, shuffle=row.shuffle, repeat=row.repeat, source=row.source)
