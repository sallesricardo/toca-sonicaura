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
