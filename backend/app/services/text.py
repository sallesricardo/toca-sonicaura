import unicodedata


def normalize(text: str) -> str:
    """Minúsculas, sem acentos e com espaços normalizados (para busca)."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.lower().split())
