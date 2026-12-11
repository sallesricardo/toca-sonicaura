"""O que cada dispositivo está tocando agora. Estado efêmero, só em memória.

Cada dispositivo manda um "batimento" a cada poucos segundos (e quando toca, pausa ou troca de faixa).
Se o servidor reiniciar, os dispositivos reenviam no próximo batimento e tudo volta sozinho.
"""
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

PLAYING_TTL = 45.0  # sem batimento por tanto tempo, deixa de aparecer
PAUSED_TTL = 600.0  # pausado continua visível por mais tempo (não há batimentos pausado)
PLAY_TAIL = 20.0  # a reprodução conta quando faltam 20 s para a faixa acabar


def play_threshold(duration: Optional[float]) -> float:
    """Posição (s) a partir da qual uma execução vira "reprodução" no histórico: quando faltam 20 s para o
    fim, mas nunca antes dos 20 s de música. Faixas com menos de 20 s contam já ao começar; com menos de
    40 s, aos 20 s. Sem saber a duração, conta aos 20 s."""
    if duration is None or duration <= 0:
        return PLAY_TAIL
    if duration < PLAY_TAIL:
        return 0.0
    return max(PLAY_TAIL, duration - PLAY_TAIL)


@dataclass
class Entry:
    owner: str
    device_id: str
    device_name: str
    track_id: Optional[int]
    play_id: Optional[str]
    playing: bool
    position: float
    duration: Optional[float]
    updated_at: float  # time.time()
    logged_play_id: Optional[str] = None


_lock = threading.Lock()
_entries: Dict[Tuple[str, str], Entry] = {}


def _alive(e: Entry, now: float) -> bool:
    return now - e.updated_at <= (PLAYING_TTL if e.playing else PAUSED_TTL)


def beat(
    owner: str,
    device_id: str,
    device_name: str,
    track_id: Optional[int],
    play_id: Optional[str],
    playing: bool,
    position: float,
    duration: Optional[float],
    track_duration: Optional[float] = None,
) -> bool:
    """Registra o batimento. True quando uma execução nova (play_id ainda não registrado) chegou ao ponto em
    que conta como reprodução (`play_threshold`); a duração do player vale mais que a gravada na faixa."""
    now = time.time()
    key = (owner, device_id)
    with _lock:
        for k in [k for k, e in _entries.items() if not _alive(e, now)]:
            del _entries[k]
        prev = _entries.get(key)
        logged = prev.logged_play_id if prev else None
        need = play_threshold(duration or track_duration)
        new_play = bool(playing and track_id is not None and play_id and play_id != logged and position >= need)
        _entries[key] = Entry(
            owner, device_id, device_name, track_id, play_id, playing, position, duration, now,
            logged_play_id=play_id if new_play else logged,
        )
        return new_play


def listing(owner: str, exclude: Optional[str] = None) -> List[Entry]:
    now = time.time()
    with _lock:
        return sorted(
            (e for e in _entries.values() if e.owner == owner and e.device_id != exclude and e.track_id is not None and _alive(e, now)),
            key=lambda e: -e.updated_at,
        )


def clear() -> None:
    with _lock:
        _entries.clear()
