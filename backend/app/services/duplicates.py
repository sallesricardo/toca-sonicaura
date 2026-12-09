"""Detecção de duplicatas em 4 camadas + recomendação de qual faixa manter.

Camadas: (1) nome+tamanho (só quando não há hash), (2) hash parcial,
(3) hash completo, (4) fingerprint acústico.
"""
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app import models
from app.config import get_settings
from app.services import fingerprint as fp
from app.services.constants import UNKNOWN_ALBUM, UNKNOWN_ARTIST
from app.services.hashing import full_hash, partial_hash
from app.services.trash import resolve_track_path

LOSSLESS_FORMATS = {"flac", "wav"}
FILENAME_SIZE_CONFIDENCE = 0.5
_METHOD_RANK = {"filename_size": 0, "fingerprint": 1, "partial_hash": 2, "hash": 3}


# --------------------------------------------------------------------------
# Recomendação
# --------------------------------------------------------------------------
def metadata_score(track: models.Track) -> int:
    """Quantos metadados úteis a faixa tem preenchidos."""
    score = 0
    if track.artista and track.artista.nome != UNKNOWN_ARTIST:
        score += 1
    if track.album and track.album.titulo != UNKNOWN_ALBUM:
        score += 1
    for value in (track.ano, track.numero_faixa, track.genero):
        if value:
            score += 1
    return score


def quality_key(track: models.Track) -> Tuple:
    """Maior é melhor: sem perdas > bitrate > metadados > tamanho > mais antiga."""
    return (
        1 if (track.formato or "").lower() in LOSSLESS_FORMATS else 0,
        track.bitrate or 0,
        metadata_score(track),
        track.tamanho_bytes or 0,
        -track.id,
    )


# --------------------------------------------------------------------------
# Union-find simples
# --------------------------------------------------------------------------
class _UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[int, int] = {}

    def find(self, x: int) -> int:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


# --------------------------------------------------------------------------
# Detecção
# --------------------------------------------------------------------------
def detect_duplicates(
    db: Session,
    progress: Optional[Any] = None,
    use_fingerprint: Optional[bool] = None,
) -> Dict[str, Any]:
    """Recalcula as duplicatas de toda a biblioteca ativa.

    Resoluções do usuário (`is_duplicate_resolved`) são preservadas: essas
    faixas ficam fora da detecção. O restante é recalculado do zero.
    """
    if use_fingerprint is None:
        use_fingerprint = get_settings().ENABLE_FINGERPRINT
    use_fingerprint = bool(use_fingerprint and fp.is_available())

    def tick(path: str = "") -> None:
        if progress:
            progress.tick(path)

    def grow(n: int) -> None:
        if progress and n:
            progress.add_total(n)

    # Limpa marcações anteriores (menos as já resolvidas pelo usuário)
    for t in (
        db.query(models.Track)
        .filter(models.Track.duplicate_of_id.isnot(None), models.Track.is_duplicate_resolved == False)
        .all()
    ):
        t.duplicate_of_id = None
        t.duplicate_method = None
        t.duplicate_confidence = 0.0
    db.commit()

    tracks: List[models.Track] = (
        db.query(models.Track)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album))
        .filter(
            models.Track.is_deleted == False,
            models.Track.is_missing == False,
            models.Track.is_duplicate_resolved == False,
            models.Track.kind == "music",
        )
        .all()
    )
    by_id = {t.id: t for t in tracks}
    paths = {t.id: resolve_track_path(t) for t in tracks}
    edges: List[Tuple[int, int, str, float]] = []
    errors = 0

    # ---- Camada 2: hash parcial --------------------------------------------
    need = [t for t in tracks if not t.partial_hash]
    grow(len(need))
    for t in need:
        try:
            t.partial_hash = partial_hash(paths[t.id])
        except OSError:
            errors += 1
        tick(os.path.basename(paths[t.id]))
    db.commit()

    # ---- Camada 3: hash completo (só para quem colide no parcial) ----------
    by_partial: Dict[str, List[models.Track]] = defaultdict(list)
    for t in tracks:
        if t.partial_hash:
            by_partial[t.partial_hash].append(t)
    candidates = [m for g in by_partial.values() if len(g) > 1 for m in g]
    need = [t for t in candidates if not t.file_hash]
    grow(len(need))
    for t in need:
        try:
            t.file_hash = full_hash(paths[t.id])
        except OSError:
            errors += 1
        tick(os.path.basename(paths[t.id]))
    db.commit()

    by_full: Dict[str, List[models.Track]] = defaultdict(list)
    for t in candidates:
        if t.file_hash:
            by_full[t.file_hash].append(t)
    for group in by_full.values():
        for other in group[1:]:
            edges.append((group[0].id, other.id, "hash", 1.0))

    # ---- Camada 1: nome + tamanho (apenas se não foi possível calcular hash)
    by_name: Dict[Tuple[str, int], List[models.Track]] = defaultdict(list)
    for t in tracks:
        if not t.partial_hash and t.tamanho_bytes:
            by_name[(os.path.basename(paths[t.id]).lower(), t.tamanho_bytes)].append(t)
    for group in by_name.values():
        for other in group[1:]:
            edges.append((group[0].id, other.id, "filename_size", FILENAME_SIZE_CONFIDENCE))

    # ---- Camada 4: fingerprint acústico ------------------------------------
    if use_fingerprint:
        need = [t for t in tracks if t.fingerprint is None]
        grow(len(need))
        # fpcalc/ffmpeg rodam fora do GIL: algumas threads aceleram bastante. O banco só é
        # tocado nesta thread.
        workers = max(1, get_settings().FINGERPRINT_WORKERS)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = pool.map(fp.compute_fingerprint, (paths[t.id] for t in need))
            for i, (t, value) in enumerate(zip(need, results), 1):
                # "" = tentamos e falhou; evita retentar até o arquivo mudar
                t.fingerprint = value or ""
                tick(os.path.basename(paths[t.id]))
                if i % 20 == 0:
                    db.commit()
        db.commit()

        uf = _UnionFind()
        for a, b, _, _ in edges:
            uf.union(a, b)
        with_fp = sorted(
            (t for t in tracks if t.fingerprint and t.duracao_segundos),
            key=lambda t: t.duracao_segundos,
        )
        raw = {t.id: fp.decode(t.fingerprint) for t in with_fp}
        grow(len(with_fp))  # a comparação também avança a barra (uma faixa por passo)
        for i, a in enumerate(with_fp):
            tick(os.path.basename(paths[a.id]))
            for b in with_fp[i + 1:]:
                if b.duracao_segundos - a.duracao_segundos > fp.MAX_DURATION_DIFF:
                    break
                if uf.find(a.id) == uf.find(b.id):
                    continue  # já ligadas por hash
                ra, rb = raw[a.id], raw[b.id]
                if ra and rb and not fp.might_match(ra, rb):
                    continue  # claramente diferentes: evita a comparação lenta
                sim = fp.similarity(a.duracao_segundos, a.fingerprint, b.duracao_segundos, b.fingerprint)
                if sim >= fp.SIMILARITY_THRESHOLD:
                    edges.append((a.id, b.id, "fingerprint", round(sim, 4)))
                    uf.union(a.id, b.id)

    # ---- Agrupa e escolhe o original recomendado ---------------------------
    uf = _UnionFind()
    for a, b, _, _ in edges:
        uf.union(a, b)
    components: Dict[int, List[int]] = defaultdict(list)
    members = {x for a, b, _, _ in edges for x in (a, b)}
    for tid in members:
        components[uf.find(tid)].append(tid)

    groups = duplicates = 0
    for ids in components.values():
        best = max((by_id[i] for i in ids), key=quality_key)
        for tid in ids:
            if tid == best.id:
                continue
            # Como esta faixa se liga à recomendada: vínculo direto, se existir; senão
            # (ligadas via outra faixa do grupo) o elo mais fraco do grupo, para não
            # prometer mais certeza do que há (ex.: cópia idêntica de um MP3 num grupo
            # cuja recomendada é o FLAC não é "idêntica" ao FLAC).
            direct = [e for e in edges if {e[0], e[1]} == {tid, best.id}]
            if direct:
                _, _, method, conf = max(direct, key=lambda e: e[3])
            else:
                comp = set(ids)
                weakest = min(
                    (e for e in edges if e[0] in comp),
                    key=lambda e: (e[3], _METHOD_RANK[e[2]]),
                )
                _, _, method, conf = weakest
            t = by_id[tid]
            t.duplicate_of_id = best.id
            t.duplicate_method = method
            t.duplicate_confidence = conf
            duplicates += 1
        groups += 1
    db.commit()

    return {
        "groups": groups,
        "duplicates": duplicates,
        "fingerprint": use_fingerprint,
        "errors": errors,
    }
