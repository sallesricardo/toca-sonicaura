"""add track_plays (uma linha por reprodução) e preenche com o que ainda existe na auditoria

Revision ID: c5d9e3b72a48
Revises: b4c8d2a91f37
Create Date: 2026-12-01 20:00:00.000000

"""
import json
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c5d9e3b72a48'
down_revision: Union[str, None] = 'b4c8d2a91f37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    plays = op.create_table(
        'track_plays',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('track_id', sa.Integer(), nullable=False),
        sa.Column('played_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['track_id'], ['tracks.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('track_plays', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_track_plays_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_track_plays_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_track_plays_track_id'), ['track_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_track_plays_played_at'), ['played_at'], unique=False)

    # Preenchimento inicial: as reproduções que ainda estão no log de atividade (retenção padrão: 90 dias)
    bind = op.get_bind()
    tracks = {r[0] for r in bind.execute(sa.text("SELECT id FROM tracks"))}
    users = {r[1]: r[0] for r in bind.execute(sa.text("SELECT id, username FROM users"))}
    rows = []
    for created_at, username, detail in bind.execute(
        sa.text("SELECT created_at, username, detail FROM audit_logs WHERE action = 'track_played' ORDER BY id")
    ):
        try:
            track_id = int(json.loads(detail or "{}")["track_id"])
        except (ValueError, KeyError, TypeError):
            continue
        if track_id not in tracks:
            continue
        if isinstance(created_at, str):  # SQLite devolve texto
            created_at = datetime.fromisoformat(created_at)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        rows.append({"user_id": users.get(username), "track_id": track_id, "played_at": created_at})
    if rows:
        op.bulk_insert(plays, rows)


def downgrade() -> None:
    with op.batch_alter_table('track_plays', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_track_plays_played_at'))
        batch_op.drop_index(batch_op.f('ix_track_plays_track_id'))
        batch_op.drop_index(batch_op.f('ix_track_plays_user_id'))
        batch_op.drop_index(batch_op.f('ix_track_plays_id'))
    op.drop_table('track_plays')
