"""add licenses e campos de licença/edição nas faixas

Revision ID: d7a1f4c93e60
Revises: c5d9e3b72a48
Create Date: 2026-12-01 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd7a1f4c93e60'
down_revision: Union[str, None] = 'c5d9e3b72a48'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CC = "https://creativecommons.org"
SEED = [
    ("CC0-1.0", "Creative Commons Zero 1.0 (domínio público)", f"{CC}/publicdomain/zero/1.0/deed.pt-br",
     "Dedicada ao domínio público sob CC0 1.0"),
    ("PDM-1.0", "Domínio público (marca CC)", f"{CC}/publicdomain/mark/1.0/deed.pt-br", "Obra em domínio público"),
    ("CC-BY-4.0", "Creative Commons Atribuição 4.0 Internacional", f"{CC}/licenses/by/4.0/deed.pt-br",
     "Licenciada sob CC BY 4.0"),
    ("CC-BY-SA-4.0", "Creative Commons Atribuição-CompartilhaIgual 4.0 Internacional", f"{CC}/licenses/by-sa/4.0/deed.pt-br",
     "Licenciada sob CC BY-SA 4.0"),
    ("CC-BY-NC-4.0", "Creative Commons Atribuição-NãoComercial 4.0 Internacional", f"{CC}/licenses/by-nc/4.0/deed.pt-br",
     "Licenciada sob CC BY-NC 4.0"),
    ("CC-BY-NC-SA-4.0", "Creative Commons Atribuição-NãoComercial-CompartilhaIgual 4.0 Internacional",
     f"{CC}/licenses/by-nc-sa/4.0/deed.pt-br", "Licenciada sob CC BY-NC-SA 4.0"),
    ("CC-BY-ND-4.0", "Creative Commons Atribuição-SemDerivações 4.0 Internacional", f"{CC}/licenses/by-nd/4.0/deed.pt-br",
     "Licenciada sob CC BY-ND 4.0"),
    ("CC-BY-NC-ND-4.0", "Creative Commons Atribuição-NãoComercial-SemDerivações 4.0 Internacional",
     f"{CC}/licenses/by-nc-nd/4.0/deed.pt-br", "Licenciada sob CC BY-NC-ND 4.0"),
]


def upgrade() -> None:
    licenses = op.create_table(
        'licenses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('codigo', sa.String(length=50), nullable=False),
        sa.Column('nome', sa.String(length=200), nullable=False),
        sa.Column('url', sa.String(length=1000), nullable=True),
        sa.Column('texto_exibicao', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('licenses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_licenses_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_licenses_codigo'), ['codigo'], unique=True)
    op.bulk_insert(licenses, [{"codigo": c, "nome": n, "url": u, "texto_exibicao": t} for c, n, u, t in SEED])

    with op.batch_alter_table('tracks', schema=None) as batch_op:
        batch_op.add_column(sa.Column('editavel', sa.Boolean(), server_default=sa.true(), nullable=False))
        batch_op.add_column(sa.Column('licenca_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('url_origem', sa.String(length=1000), nullable=True))
        batch_op.create_index(batch_op.f('ix_tracks_licenca_id'), ['licenca_id'], unique=False)
        batch_op.create_foreign_key('fk_tracks_licenca_id', 'licenses', ['licenca_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('tracks', schema=None) as batch_op:
        batch_op.drop_constraint('fk_tracks_licenca_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_tracks_licenca_id'))
        batch_op.drop_column('url_origem')
        batch_op.drop_column('licenca_id')
        batch_op.drop_column('editavel')
    with op.batch_alter_table('licenses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_licenses_codigo'))
        batch_op.drop_index(batch_op.f('ix_licenses_id'))
    op.drop_table('licenses')
