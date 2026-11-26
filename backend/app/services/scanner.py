import os
import re
from typing import Dict, Any, List, Optional
from pathlib import Path
import mutagen
from mutagen.easyid3 import EasyID3
from sqlalchemy.orm import Session

from app import models

SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".ogg", ".m4a", ".wav"}


def clean_title_from_filename(filename: str) -> str:
    """Extrai um título limpo a partir do nome do arquivo (ex: '01 - Minha Musica.mp3' -> 'Minha Musica')."""
    stem = Path(filename).stem
    # Remove numeração inicial padrão como "01 - ", "01. ", "01 "
    cleaned = re.sub(r"^\d+[\s\.\-_]+", "", stem)
    return cleaned.strip() if cleaned.strip() else stem


def parse_track_number(raw_val: Any) -> Optional[int]:
    if not raw_val:
        return None
    try:
        # Pode vir como "1", "1/12"
        first_part = str(raw_val).split("/")[0].strip()
        return int(first_part)
    except (ValueError, TypeError):
        return None


def parse_year(raw_val: Any) -> Optional[int]:
    if not raw_val:
        return None
    try:
        # Pode vir como "1973" ou "1973-03-01"
        match = re.search(r"\b(\d{4})\b", str(raw_val))
        if match:
            return int(match.group(1))
    except (ValueError, TypeError):
        pass
    return None


def get_or_create_artist(db: Session, name: str) -> models.Artist:
    nome_limpo = name.strip()
    nome_norm = nome_limpo.lower()
    artist = (
        db.query(models.Artist)
        .filter(models.Artist.nome_normalizado == nome_norm)
        .first()
    )
    if not artist:
        artist = models.Artist(nome=nome_limpo, nome_normalizado=nome_norm)
        db.add(artist)
        db.flush()
    return artist


def get_or_create_album(
    db: Session, title: str, artist_id: Optional[int], year: Optional[int]
) -> models.Album:
    titulo_limpo = title.strip()
    album = (
        db.query(models.Album)
        .filter(models.Album.titulo == titulo_limpo, models.Album.artista_id == artist_id)
        .first()
    )
    if not album:
        album = models.Album(titulo=titulo_limpo, artista_id=artist_id, ano=year)
        db.add(album)
        db.flush()
    elif year and not album.ano:
        album.ano = year
        db.flush()
    return album


def extract_metadata(file_path: str) -> Dict[str, Any]:
    ext = Path(file_path).suffix.lower()
    fallback_title = clean_title_from_filename(os.path.basename(file_path))
    fallback_artist = "Artista Desconhecido"
    fallback_album = "Álbum Desconhecido"

    data = {
        "titulo": fallback_title,
        "artista": fallback_artist,
        "album": fallback_album,
        "numero_faixa": None,
        "genero": None,
        "ano": None,
        "formato": ext.lstrip("."),
        "duracao_segundos": None,
        "tamanho_bytes": os.path.getsize(file_path),
    }

    try:
        audio = mutagen.File(file_path, easy=True)
        if audio is None:
            audio = mutagen.File(file_path)

        if audio is not None:
            # Informações de stream / áudio
            if hasattr(audio, "info") and audio.info:
                if hasattr(audio.info, "length") and audio.info.length:
                    data["duracao_segundos"] = round(float(audio.info.length), 2)

            # Tags ID3 / Vorbis Comments / MP4
            if hasattr(audio, "tags") and audio.tags:
                tags = audio.tags
                # Título
                title = tags.get("title")
                if title:
                    val = title[0] if isinstance(title, list) else str(title)
                    if val.strip():
                        data["titulo"] = val.strip()

                # Artista
                artist = tags.get("artist")
                if artist:
                    val = artist[0] if isinstance(artist, list) else str(artist)
                    if val.strip():
                        data["artista"] = val.strip()

                # Álbum
                album = tags.get("album")
                if album:
                    val = album[0] if isinstance(album, list) else str(album)
                    if val.strip():
                        data["album"] = val.strip()

                # Faixa
                track_num = tags.get("tracknumber")
                if track_num:
                    val = track_num[0] if isinstance(track_num, list) else str(track_num)
                    data["numero_faixa"] = parse_track_number(val)

                # Gênero
                genre = tags.get("genre")
                if genre:
                    val = genre[0] if isinstance(genre, list) else str(genre)
                    if val.strip():
                        data["genero"] = val.strip()

                # Ano / Data
                date_val = tags.get("date")
                if date_val:
                    val = date_val[0] if isinstance(date_val, list) else str(date_val)
                    data["ano"] = parse_year(val)
    except Exception:
        # Se falhar a leitura com mutagen (arquivo corrompido ou sem tags), usa fallback
        pass

    return data


def scan_directory(db: Session, base_dir: str) -> Dict[str, Any]:
    from app.config import get_settings

    if not os.path.exists(base_dir):
        raise FileNotFoundError(f"Diretório não encontrado: {base_dir}")

    settings = get_settings()
    configured_music_dir = os.path.abspath(settings.MUSIC_DIR)
    abs_base_dir = os.path.abspath(base_dir)

    total_scanned = 0
    added_count = 0
    updated_count = 0
    errors: List[str] = []

    for root, _, files in os.walk(abs_base_dir):
        for file in sorted(files):
            ext = Path(file).suffix.lower()
            if ext not in SUPPORTED_EXTENSIONS:
                continue

            full_path = os.path.join(root, file)
            total_scanned += 1

            try:
                # Salva caminho relativo ao MUSIC_DIR configurado se estiver dentro dele,
                # ou caminho absoluto caso esteja em diretório externo
                try:
                    rel_to_configured = os.path.relpath(full_path, configured_music_dir)
                    if not rel_to_configured.startswith(".."):
                        saved_path = rel_to_configured
                    else:
                        saved_path = full_path
                except ValueError:
                    saved_path = full_path

                meta = extract_metadata(full_path)

                artist = get_or_create_artist(db, meta["artista"])
                album = get_or_create_album(db, meta["album"], artist.id, meta["ano"])

                existing_track = (
                    db.query(models.Track)
                    .filter(models.Track.caminho_arquivo == saved_path)
                    .first()
                )

                if existing_track:
                    existing_track.titulo = meta["titulo"]
                    existing_track.artista_id = artist.id
                    existing_track.album_id = album.id
                    existing_track.numero_faixa = meta["numero_faixa"]
                    existing_track.genero = meta["genero"]
                    existing_track.ano = meta["ano"]
                    existing_track.formato = meta["formato"]
                    existing_track.tamanho_bytes = meta["tamanho_bytes"]
                    existing_track.duracao_segundos = meta["duracao_segundos"]
                    existing_track.is_deleted = False
                    updated_count += 1
                else:
                    new_track = models.Track(
                        titulo=meta["titulo"],
                        artista_id=artist.id,
                        album_id=album.id,
                        numero_faixa=meta["numero_faixa"],
                        genero=meta["genero"],
                        ano=meta["ano"],
                        caminho_arquivo=saved_path,
                        formato=meta["formato"],
                        tamanho_bytes=meta["tamanho_bytes"],
                        duracao_segundos=meta["duracao_segundos"],
                        is_deleted=False,
                    )
                    db.add(new_track)
                    added_count += 1

                db.flush()
            except Exception as e:
                errors.append(f"Erro ao processar {full_path}: {str(e)}")

    db.commit()

    return {
        "scanned": total_scanned,
        "added": added_count,
        "updated": updated_count,
        "errors": errors,
    }
