"""Executa o scan da biblioteca em uma thread e expõe o progresso.

O estado vive em memória do processo: use um único worker do uvicorn
(o padrão). Para múltiplos workers, mova o estado para o banco.
"""
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database import SessionLocal
from app.services.scanner import scan_directory

MAX_ERRORS_KEPT = 50


class ScanState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.id: Optional[str] = None
        self.state = "idle"  # idle | running | completed | failed
        self.music_dir: Optional[str] = None
        self.total = 0
        self.processed = 0
        self.added = 0
        self.updated = 0
        self.unchanged = 0
        self.missing = 0
        self.error_count = 0
        self.errors: List[str] = []
        self.current_file: Optional[str] = None
        self.fatal_error: Optional[str] = None
        self.started_at: Optional[datetime] = None
        self.finished_at: Optional[datetime] = None

    # --- API usada pelo scanner -------------------------------------------
    def set_total(self, total: int) -> None:
        with self._lock:
            self.total = total

    def step(self, path: str, outcome: str) -> None:
        with self._lock:
            self.processed += 1
            self.current_file = os.path.basename(path)
            if outcome == "added":
                self.added += 1
            elif outcome == "updated":
                self.updated += 1
            elif outcome == "unchanged":
                self.unchanged += 1

    def add_error(self, message: str) -> None:
        with self._lock:
            self.error_count += 1
            if len(self.errors) < MAX_ERRORS_KEPT:
                self.errors.append(message)

    # --- controle ---------------------------------------------------------
    def try_start(self, music_dir: str) -> bool:
        with self._lock:
            if self.state == "running":
                return False
            self.id = uuid.uuid4().hex
            self.state = "running"
            self.music_dir = music_dir
            self.total = self.processed = 0
            self.added = self.updated = self.unchanged = self.missing = 0
            self.error_count = 0
            self.errors = []
            self.current_file = None
            self.fatal_error = None
            self.started_at = datetime.now(timezone.utc)
            self.finished_at = None
            return True

    def finish(self, result: Optional[Dict[str, Any]], fatal: Optional[str]) -> None:
        with self._lock:
            if result is not None:
                self.missing = result["missing"]
            self.fatal_error = fatal
            self.state = "failed" if fatal else "completed"
            self.current_file = None
            self.finished_at = datetime.now(timezone.utc)

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "id": self.id,
                "state": self.state,
                "music_dir": self.music_dir,
                "total": self.total,
                "processed": self.processed,
                "added": self.added,
                "updated": self.updated,
                "unchanged": self.unchanged,
                "missing": self.missing,
                "error_count": self.error_count,
                "errors": list(self.errors),
                "current_file": self.current_file,
                "fatal_error": self.fatal_error,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }


scan_state = ScanState()


def _run(music_dir: str) -> None:
    db = SessionLocal()
    try:
        result = scan_directory(db, music_dir, progress=scan_state)
        scan_state.finish(result, None)
    except Exception as e:  # falha geral (ex.: diretório sumiu no meio)
        scan_state.finish(None, str(e))
    finally:
        db.close()


def start_scan(music_dir: str) -> bool:
    """Inicia o scan em background. Retorna False se já houver um em andamento."""
    if not scan_state.try_start(music_dir):
        return False
    threading.Thread(target=_run, args=(music_dir,), name="scan", daemon=True).start()
    return True
