"""add track_lyrics (letras buscadas no LRCLIB)

Revision ID: f9c3d6a21b85
Revises: e8b2c5f10a74
Create Date: 2026-12-02 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f9c3d6a21b85'
down_revision: Union[str, None] = 'e8b2c5f10a74'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'track_lyrics',
        sa.Column('track_id', sa.Integer(), nullable=False),
        sa.Column('plain', sa.Text(), nullable=True),
        sa.Column('synced', sa.Text(), nullable=True),
        sa.Column('instrumental', sa.Boolean(), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['track_id'], ['tracks.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('track_id'),
    )


def downgrade() -> None:
    op.drop_table('track_lyrics')
