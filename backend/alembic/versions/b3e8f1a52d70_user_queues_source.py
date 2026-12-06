"""user_queues.source (origem do modo aleatório)

Revision ID: b3e8f1a52d70
Revises: a1d4e7b30c92
Create Date: 2026-12-05 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b3e8f1a52d70'
down_revision: Union[str, None] = 'a1d4e7b30c92'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('user_queues') as batch:
        batch.add_column(sa.Column('source', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('user_queues') as batch:
        batch.drop_column('source')
