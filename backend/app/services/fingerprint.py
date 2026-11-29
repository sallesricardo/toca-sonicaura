"""Fingerprint acústico (camada 4) via pyacoustid/chromaprint.

Opcional: se a libchromaprint/fpcalc ou o decodificador de áudio (ffmpeg)
não estiverem disponíveis, a camada é simplesmente desativada.
"""
from typing import Optional

try:
    import acoustid

    _AVAILABLE = bool(acoustid.have_chromaprint or acoustid.FPCALC_COMMAND)
except Exception:  # pragma: no cover - depende do ambiente
    acoustid = None
    _AVAILABLE = False

# Acima disso consideramos que é a mesma gravação (formatos/bitrates diferentes
# ficam em ~1.0; músicas diferentes ficam perto de 0).
SIMILARITY_THRESHOLD = 0.9
# Durações muito diferentes não são a mesma faixa.
MAX_DURATION_DIFF = 3.0


def is_available() -> bool:
    return _AVAILABLE


def compute_fingerprint(path: str) -> Optional[str]:
    """Retorna o chromaprint codificado (texto) ou None se falhar."""
    if not _AVAILABLE:
        return None
    try:
        _duration, encoded = acoustid.fingerprint_file(path)
        return encoded.decode() if isinstance(encoded, bytes) else str(encoded)
    except Exception:
        return None


def similarity(duration_a: float, fp_a: str, duration_b: float, fp_b: str) -> float:
    try:
        return float(
            acoustid.compare_fingerprints(
                (duration_a, fp_a.encode()), (duration_b, fp_b.encode())
            )
        )
    except Exception:
        return 0.0


# --- Pré-filtro barato -----------------------------------------------------
# `similarity` (acoustid.compare_fingerprints) é Python puro: ~40 ms por par. Numa biblioteca
# grande, comparar todos os pares com durações próximas leva horas. Antes dele, um teste
# barato descarta quase todos os pares: um bloco do meio de A é procurado em B (com
# deslocamentos de até ±_SHIFT quadros) por comparação de bits. Só quem passa vai à comparação
# completa. O teste só pode errar para "talvez", nunca descartar uma cópia verdadeira.
_BLOCK = 64  # quadros (~8 s)
_SHIFT = 30  # ~3,7 s de deslocamento entre as duas gravações
_PREFILTER = 0.70  # similaridade mínima de bits (músicas diferentes ficam perto de 0,5)


def decode(fingerprint: str) -> Optional[list]:
    """Fingerprint em texto -> lista de inteiros de 32 bits (None se inválido)."""
    if not _AVAILABLE or not fingerprint:
        return None
    try:
        values, _algo = acoustid.chromaprint.decode_fingerprint(fingerprint.encode())
        return list(values)
    except Exception:
        return None


def might_match(a: list, b: list) -> bool:
    if len(a) < _BLOCK + 2 * _SHIFT or len(b) < _BLOCK + 2 * _SHIFT:
        return True  # curto demais para o atalho: deixa a comparação completa decidir
    start = (len(a) - _BLOCK) // 2
    block = a[start : start + _BLOCK]
    limit = int((1 - _PREFILTER) * 32 * _BLOCK)  # máximo de bits diferentes
    for off in range(-_SHIFT, _SHIFT + 1):
        j = start + off
        if j < 0 or j + _BLOCK > len(b):
            continue
        diff = 0
        for x, y in zip(block, b[j : j + _BLOCK]):
            diff += ((x ^ y) & 0xFFFFFFFF).bit_count()
            if diff > limit:
                break
        else:
            return True
    return False
