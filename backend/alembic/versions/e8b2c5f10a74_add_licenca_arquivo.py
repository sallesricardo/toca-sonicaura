"""add tracks.licenca_arquivo (licença/copyright declarados no arquivo)

Revision ID: e8b2c5f10a74
Revises: d7a1f4c93e60
Create Date: 2026-12-02 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e8b2c5f10a74'
down_revision: Union[str, None] = 'd7a1f4c93e60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('tracks', schema=None) as batch_op:
        batch_op.add_column(sa.Column('licenca_arquivo', sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('tracks', schema=None) as batch_op:
        batch_op.drop_column('licenca_arquivo')
