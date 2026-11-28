"""Limite de tentativas de login (em memória, por processo — mesmo modelo do scan)."""
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from app.config import get_settings

_lock = threading.Lock()
_fails: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
_IP_FACTOR = 4  # o IP sozinho (várias contas) tem um teto maior que IP+usuário


def _keys(ip: Optional[str], username: str):
    u = username.strip().lower()[:100]
    return (ip or "?", u), (ip or "?", "*")


def _prune(q: Deque[float], now: float, window: int) -> None:
    while q and now - q[0] > window:
        q.popleft()


def retry_after(ip: Optional[str], username: str) -> int:
    """Segundos até poder tentar de novo (0 = liberado)."""
    s = get_settings()
    if s.LOGIN_MAX_ATTEMPTS <= 0:
        return 0
    now = time.monotonic()
    wait = 0
    with _lock:
        for key, limit in zip(_keys(ip, username), (s.LOGIN_MAX_ATTEMPTS, s.LOGIN_MAX_ATTEMPTS * _IP_FACTOR)):
            q = _fails[key]
            _prune(q, now, s.LOGIN_WINDOW_SECONDS)
            if len(q) >= limit:
                wait = max(wait, int(s.LOGIN_WINDOW_SECONDS - (now - q[0])) + 1)
    return wait


def record_failure(ip: Optional[str], username: str) -> None:
    now = time.monotonic()
    with _lock:
        for key in _keys(ip, username):
            _fails[key].append(now)


def clear(ip: Optional[str], username: str) -> None:
    with _lock:
        _fails.pop(_keys(ip, username)[0], None)


def reset_all() -> None:
    with _lock:
        _fails.clear()
