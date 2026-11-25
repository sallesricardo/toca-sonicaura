"""initial migration

Revision ID: 0f293824d3e6
Revises: 
Create Date: 2026-11-25 12:45:17.860132

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0f293824d3e6'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'artists',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=255), nullable=False),
        sa.Column('nome_normalizado', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_artists_id', 'artists', ['id'], unique=False)
    op.create_index('ix_artists_nome', 'artists', ['nome'], unique=False)
    op.create_index('ix_artists_nome_normalizado', 'artists', ['nome_normalizado'], unique=False)

    op.create_table(
        'albums',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('titulo', sa.String(length=255), nullable=False),
        sa.Column('artista_id', sa.Integer(), nullable=True),
        sa.Column('ano', sa.Integer(), nullable=True),
        sa.Column('capa_caminho', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.ForeignKeyConstraint(['artista_id'], ['artists.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_albums_id', 'albums', ['id'], unique=False)
    op.create_index('ix_albums_artista_id', 'albums', ['artista_id'], unique=False)

    op.create_table(
        'tracks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('titulo', sa.String(length=255), nullable=False),
        sa.Column('artista_id', sa.Integer(), nullable=True),
        sa.Column('album_id', sa.Integer(), nullable=True),
        sa.Column('numero_faixa', sa.Integer(), nullable=True),
        sa.Column('genero', sa.String(length=100), nullable=True),
        sa.Column('ano', sa.Integer(), nullable=True),
        sa.Column('caminho_arquivo', sa.String(length=1000), nullable=False),
        sa.Column('formato', sa.String(length=20), nullable=True),
        sa.Column('tamanho_bytes', sa.BigInteger(), nullable=True),
        sa.Column('duracao_segundos', sa.Float(), nullable=True),
        sa.Column('file_hash', sa.String(length=64), nullable=True),
        sa.Column('partial_hash', sa.String(length=64), nullable=True),
        sa.Column('fingerprint', sa.String(length=64), nullable=True),
        sa.Column('duplicate_of_id', sa.Integer(), nullable=True),
        sa.Column('duplicate_method', sa.String(length=20), nullable=True),
        sa.Column('duplicate_confidence', sa.Float(), nullable=True),
        sa.Column('trashed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('trashed_original_path', sa.String(length=1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['album_id'], ['albums.id'], ),
        sa.ForeignKeyConstraint(['artista_id'], ['artists.id'], ),
        sa.ForeignKeyConstraint(['duplicate_of_id'], ['tracks.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_tracks_album_id', 'tracks', ['album_id'], unique=False)
    op.create_index('ix_tracks_artista_id', 'tracks', ['artista_id'], unique=False)
    op.create_index('ix_tracks_duplicate_of_id', 'tracks', ['duplicate_of_id'], unique=False)
    op.create_index('ix_tracks_file_hash', 'tracks', ['file_hash'], unique=False)
    op.create_index('ix_tracks_fingerprint', 'tracks', ['fingerprint'], unique=False)
    op.create_index('ix_tracks_id', 'tracks', ['id'], unique=False)
    op.create_index('ix_tracks_partial_hash', 'tracks', ['partial_hash'], unique=False)
    op.create_index('ix_tracks_titulo', 'tracks', ['titulo'], unique=False)

    op.create_table(
        'trashed_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('track_id', sa.Integer(), nullable=False),
        sa.Column('caminho_original', sa.String(length=1000), nullable=False),
        sa.Column('caminho_trash', sa.String(length=1000), nullable=False),
        sa.Column('data_exclusao', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.ForeignKeyConstraint(['track_id'], ['tracks.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_trashed_items_id', 'trashed_items', ['id'], unique=False)
    op.create_index('ix_trashed_items_track_id', 'trashed_items', ['track_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_trashed_items_track_id', table_name='trashed_items')
    op.drop_index('ix_trashed_items_id', table_name='trashed_items')
    op.drop_table('trashed_items')
    op.drop_index('ix_tracks_titulo', table_name='tracks')
    op.drop_index('ix_tracks_partial_hash', table_name='tracks')
    op.drop_index('ix_tracks_id', table_name='tracks')
    op.drop_index('ix_tracks_fingerprint', table_name='tracks')
    op.drop_index('ix_tracks_file_hash', table_name='tracks')
    op.drop_index('ix_tracks_duplicate_of_id', table_name='tracks')
    op.drop_index('ix_tracks_artista_id', table_name='tracks')
    op.drop_index('ix_tracks_album_id', table_name='tracks')
    op.drop_table('tracks')
    op.drop_index('ix_albums_artista_id', table_name='albums')
    op.drop_index('ix_albums_id', table_name='albums')
    op.drop_table('albums')
    op.drop_index('ix_artists_nome_normalizado', table_name='artists')
    op.drop_index('ix_artists_nome', table_name='artists')
    op.drop_index('ix_artists_id', table_name='artists')
    op.drop_table('artists')
