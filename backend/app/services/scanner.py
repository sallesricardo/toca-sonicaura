import os
import re
from typing import Dict, Any, List, Optional
from pathlib import Path
import mutagen
from sqlalchemy.orm import Session

from app import models
from app.services.constants import TMP_PREFIX, UNKNOWN_ALBUM, UNKNOWN_ARTIST
from app.services.covers import ensure_album_cover, find_external_cover
from app.services.license_tags import match_license, read_license_info
from app.services.text import normalize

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
        artist = models.Artist(nome=nome_limpo, nome_normalizado=nome_norm, busca=normalize(nome_limpo))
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
        artist_name = db.get(models.Artist, artist_id).nome if artist_id else ""
        album = models.Album(
            titulo=titulo_limpo,
            artista_id=artist_id,
            ano=year,
            busca=normalize(f"{titulo_limpo} {artist_name}"),
        )
        db.add(album)
        db.flush()
    elif year and not album.ano:
        album.ano = year
        db.flush()
    return album


def _tag_text(tags: Any, easy_key: str, frame_id: Optional[str] = None) -> Optional[str]:
    """Lê uma tag pela chave "easy" (Vorbis/MP4/EasyID3) ou, se for ID3 cru (WAV), pelo frame."""
    try:
        value = tags.get(easy_key)
    except Exception:
        value = None
    if value:
        text = value[0] if isinstance(value, list) else value
        return str(text).strip() or None
    if frame_id and hasattr(tags, "getall"):
        frames = tags.getall(frame_id)
        if frames and frames[0].text:
            return str(frames[0].text[0]).strip() or None
    return None


def extract_metadata(file_path: str) -> Dict[str, Any]:
    ext = Path(file_path).suffix.lower()
    st = os.stat(file_path)

    data: Dict[str, Any] = {
        "titulo": clean_title_from_filename(os.path.basename(file_path)),
        "artista": UNKNOWN_ARTIST,
        "album": UNKNOWN_ALBUM,
        "album_artista": None,  # só se o arquivo tiver a tag; senão = artista da faixa
        "numero_faixa": None,
        "genero": None,
        "ano": None,
        "formato": ext.lstrip("."),
        "duracao_segundos": None,
        "bitrate": None,
        "tamanho_bytes": st.st_size,
        "mtime": st.st_mtime,
    }

    try:
        audio = mutagen.File(file_path, easy=True)
        if audio is None:
            audio = mutagen.File(file_path)

        if audio is not None:
            info = getattr(audio, "info", None)
            if info:
                if getattr(info, "length", None):
                    data["duracao_segundos"] = round(float(info.length), 2)
                if getattr(info, "bitrate", None):
                    data["bitrate"] = int(round(info.bitrate / 1000))

            tags = getattr(audio, "tags", None)
            if tags:
                data["titulo"] = _tag_text(tags, "title", "TIT2") or data["titulo"]
                data["artista"] = _tag_text(tags, "artist", "TPE1") or data["artista"]
                data["album"] = _tag_text(tags, "album", "TALB") or data["album"]
                data["album_artista"] = _tag_text(tags, "albumartist", "TPE2")
                data["numero_faixa"] = parse_track_number(_tag_text(tags, "tracknumber", "TRCK"))
                data["genero"] = _tag_text(tags, "genre", "TCON")
                data["ano"] = parse_year(_tag_text(tags, "date", "TDRC"))
    except Exception:
        # Arquivo corrompido ou sem tags: usa os valores de fallback
        pass

    data.update(read_license_info(file_path))
    return data


def apply_license_from_file(db: Session, track: models.Track, meta: Dict[str, Any]) -> None:
    """Guarda o que o arquivo declara e, só se a faixa ainda não tem licença, usa a cadastrada que bate
    com o link. Nunca troca uma licença já definida; `url_origem` só entra se estiver vazia."""
    text = meta.get("licenca_arquivo")
    track.licenca_arquivo = text
    if track.licenca_id is None and text:
        lic = match_license(text, db.query(models.License).all())
        if lic is not None:
            track.licenca_id = lic.id
    if track.url_origem is None and meta.get("origem_url"):
        track.url_origem = meta["origem_url"]


def apply_meta(db: Session, track: models.Track, meta: Dict[str, Any]) -> models.Album:
    """Preenche a faixa a partir dos metadados lidos do arquivo.

    Usado pelo scan e pela edição de metadados, para que o banco sempre
    reflita exatamente o que um novo scan leria do arquivo.
    """
    artist = get_or_create_artist(db, meta["artista"])
    album_artist = (
        get_or_create_artist(db, meta["album_artista"]) if meta.get("album_artista") else artist
    )
    album = get_or_create_album(db, meta["album"], album_artist.id, meta["ano"])

    track.titulo = meta["titulo"]
    track.busca = normalize(f"{meta['titulo']} {artist.nome} {album.titulo}")
    track.artista_id = artist.id
    track.album_id = album.id
    track.numero_faixa = meta["numero_faixa"]
    track.genero = meta["genero"]
    track.ano = meta["ano"]
    track.formato = meta["formato"]
    track.bitrate = meta["bitrate"]
    track.tamanho_bytes = meta["tamanho_bytes"]
    track.mtime = meta["mtime"]
    track.duracao_segundos = meta["duracao_segundos"]
    track.is_missing = False
    return album


def reread_licenses(db: Session, progress: Optional[Any] = None) -> Dict[str, Any]:
    """Relê só a licença/origem declaradas nas tags de todas as faixas, sem reescanear o resto.

    Mesmas regras do scan (`apply_license_from_file`): não troca licença já definida. Faixas cujo arquivo
    sumiu são ignoradas. Devolve `{"scanned", "updated", "unchanged"}`."""
    from app.config import get_settings

    music_dir = os.path.abspath(get_settings().MUSIC_DIR)
    tracks = db.query(models.Track).filter(models.Track.is_deleted == False, models.Track.is_missing == False).all()
    if progress:
        progress.set_total(len(tracks))
    updated = unchanged = 0
    for track in tracks:
        outcome = "unchanged"
        path = _resolve_saved_path(track.caminho_arquivo, music_dir)
        try:
            if os.path.isfile(path):
                before = (track.licenca_arquivo, track.licenca_id, track.url_origem)
                apply_license_from_file(db, track, read_license_info(path))
                if before != (track.licenca_arquivo, track.licenca_id, track.url_origem):
                    outcome = "updated"
                db.commit()
        except Exception as e:
            db.rollback()
            if progress:
                progress.add_error(f"Erro ao ler {path}: {e}")
        if outcome == "updated":
            updated += 1
        else:
            unchanged += 1
        if progress:
            progress.step(path, outcome)
    return {"scanned": len(tracks), "updated": updated, "unchanged": unchanged}


def _resolve_saved_path(saved_path: str, music_dir: str) -> str:
    """Caminho absoluto de uma faixa a partir do valor salvo no banco."""
    if os.path.isabs(saved_path):
        return saved_path
    return os.path.normpath(os.path.join(music_dir, saved_path))


def _is_inside(path: str, base: str) -> bool:
    try:
        return os.path.commonpath([path, base]) == base
    except ValueError:  # discos diferentes (Windows)
        return False


def _list_audio_files(base_dir: str, skip_dir: Optional[str] = None) -> List[str]:
    found: List[str] = []
    for root, dirs, files in os.walk(base_dir):
        if skip_dir:  # nunca indexar a lixeira, mesmo que fique dentro da biblioteca
            dirs[:] = [d for d in dirs if os.path.abspath(os.path.join(root, d)) != skip_dir]
        for file in sorted(files):
            if file.startswith(TMP_PREFIX):  # temporários da gravação de tags
                continue
            if Path(file).suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append(os.path.join(root, file))
    found.sort()
    return found


def scan_directory(
    db: Session,
    base_dir: str,
    progress: Optional[Any] = None,
) -> Dict[str, Any]:
    """Escaneia `base_dir` de forma incremental.

    - Arquivos novos ou alterados (mtime/tamanho) são lidos e gravados.
    - Arquivos inalterados são pulados sem abrir o áudio (exceto para procurar a
      capa de um álbum que ainda não foi verificado).
    - Faixas cujo arquivo sumiu do disco (dentro de `base_dir`) ficam `is_missing`;
      se o arquivo voltar, a marca é removida.

    `progress` é opcional: qualquer objeto com os métodos `set_total`, `step`
    e `add_error` (ver `scan_manager.ScanState`).
    """
    from app.config import get_settings

    if not os.path.exists(base_dir):
        raise FileNotFoundError(f"Diretório não encontrado: {base_dir}")

    settings = get_settings()
    configured_music_dir = os.path.abspath(settings.MUSIC_DIR)
    abs_base_dir = os.path.abspath(base_dir)

    files = _list_audio_files(abs_base_dir, os.path.abspath(settings.TRASH_DIR))
    if progress:
        progress.set_total(len(files))

    # Faixas na lixeira ficam de fora: um arquivo novo no mesmo caminho vira uma faixa nova
    existing_by_path = {
        t.caminho_arquivo: t
        for t in db.query(models.Track).filter(models.Track.is_deleted == False).all()
    }

    seen_saved_paths = set()
    external_cover_cache: Dict[str, Optional[str]] = {}
    added = updated = unchanged = 0
    errors: List[str] = []

    for full_path in files:
        # Salva caminho relativo ao MUSIC_DIR configurado se estiver dentro dele,
        # ou caminho absoluto caso esteja em diretório externo
        if _is_inside(full_path, configured_music_dir):
            saved_path = os.path.relpath(full_path, configured_music_dir)
        else:
            saved_path = full_path
        seen_saved_paths.add(saved_path)

        outcome = "unchanged"
        try:
            existing = existing_by_path.get(saved_path)
            if existing is not None and not existing.is_missing:
                st = os.stat(full_path)
                if (
                    existing.mtime is not None
                    and abs(existing.mtime - st.st_mtime) < 1e-6
                    and existing.tamanho_bytes == st.st_size
                ):
                    unchanged += 1
                    _backfill_cover(db, existing, full_path, external_cover_cache)
                    if progress:
                        progress.step(full_path, "unchanged")
                    continue

            meta = extract_metadata(full_path)
            if existing is not None:
                track = existing
                album = apply_meta(db, track, meta)
                apply_license_from_file(db, track, meta)
                # Conteúdo mudou: hashes/fingerprint e resolução de duplicata perdem a validade
                track.file_hash = None
                track.partial_hash = None
                track.fingerprint = None
                track.is_duplicate_resolved = False
                updated += 1
                outcome = "updated"
            else:
                track = models.Track(caminho_arquivo=saved_path, is_deleted=False)
                album = apply_meta(db, track, meta)
                apply_license_from_file(db, track, meta)
                db.add(track)
                existing_by_path[saved_path] = track
                added += 1
                outcome = "added"

            if not album.capa_caminho:
                ensure_album_cover(db, album, full_path)

            db.commit()  # por arquivo: o progresso persiste e um erro não perde o lote
        except Exception as e:
            db.rollback()
            msg = f"Erro ao processar {full_path}: {e}"
            errors.append(msg)
            if progress:
                progress.add_error(msg)
            outcome = "error"
        if progress and outcome != "unchanged":
            progress.step(full_path, outcome)

    # Órfãos: faixas dentro de base_dir cujo arquivo não foi encontrado
    missing = 0
    for saved_path, track in existing_by_path.items():
        if saved_path in seen_saved_paths or track.is_deleted or track.is_missing:
            continue
        abs_path = _resolve_saved_path(saved_path, configured_music_dir)
        if _is_inside(abs_path, abs_base_dir) and not os.path.isfile(abs_path):
            track.is_missing = True
            missing += 1
    db.commit()

    return {
        "scanned": len(files),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "missing": missing,
        "errors": errors,
    }


def _backfill_cover(
    db: Session,
    track: models.Track,
    full_path: str,
    external_cache: Dict[str, Optional[str]],
) -> None:
    """Procura capa para álbuns de faixas inalteradas (bibliotecas já indexadas)."""
    album = track.album
    if album is None or album.titulo == UNKNOWN_ALBUM or album.capa_caminho:
        return
    if not album.capa_verificada:
        ensure_album_cover(db, album, full_path)
    else:
        # Já verificado sem sucesso: só vale olhar de novo a pasta (barato) por uma capa externa nova
        directory = os.path.dirname(full_path)
        if directory not in external_cache:
            external_cache[directory] = find_external_cover(directory)
        if external_cache[directory]:
            album.capa_caminho = external_cache[directory]
    if album.capa_caminho or not album.capa_verificada:
        db.commit()
