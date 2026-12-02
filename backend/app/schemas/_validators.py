from typing import Optional


def http_url(value: Optional[str]) -> Optional[str]:
    """Links só podem ser http(s): o front os exibe como <a href> (nada de javascript:)."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if not value.lower().startswith(("http://", "https://")):
        raise ValueError("O link precisa começar com http:// ou https://")
    return value
