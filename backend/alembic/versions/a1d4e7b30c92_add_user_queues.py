"""add user_queues (fila de reprodução por usuário)

Revision ID: a1d4e7b30c92
Revises: f9c3d6a21b85
Create Date: 2026-12-03 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1d4e7b30c92'
down_revision: Union[str, None] = 'f9c3d6a21b85'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'user_queues',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('items', sa.JSON(), nullable=False),
        sa.Column('current_index', sa.Integer(), nullable=False),
        sa.Column('position', sa.Float(), nullable=False),
        sa.Column('shuffle', sa.Boolean(), nullable=False),
        sa.Column('repeat', sa.String(length=3), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
    )


def downgrade() -> None:
    op.drop_table('user_queues')
