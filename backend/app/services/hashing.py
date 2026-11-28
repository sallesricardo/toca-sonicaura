import hashlib
import os

PARTIAL_CHUNK = 64 * 1024  # 64 KB do início + 64 KB do fim
FULL_CHUNK = 1024 * 1024


def partial_hash(path: str) -> str:
    """SHA-256 do tamanho + primeiros 64 KB + últimos 64 KB (camada 2)."""
    size = os.path.getsize(path)
    h = hashlib.sha256()
    h.update(str(size).encode())
    with open(path, "rb") as f:
        if size <= 2 * PARTIAL_CHUNK:
            h.update(f.read())
        else:
            h.update(f.read(PARTIAL_CHUNK))
            f.seek(-PARTIAL_CHUNK, os.SEEK_END)
            h.update(f.read(PARTIAL_CHUNK))
    return h.hexdigest()


def full_hash(path: str) -> str:
    """SHA-256 do arquivo inteiro (camada 3)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(FULL_CHUNK):
            h.update(chunk)
    return h.hexdigest()
