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
from app.services import audit
from app.services.duplicates import detect_duplicates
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
        self.kind = "scan"
        self.phase: Optional[str] = None
        self.scanned = 0
        self.duplicate_groups = 0
        self.duplicate_tracks = 0
        self.fingerprint_enabled = False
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

    def add_total(self, n: int) -> None:
        with self._lock:
            self.total += n

    def tick(self, path: str = "") -> None:
        """Avanço genérico (fase de duplicatas): só conta o progresso."""
        with self._lock:
            self.processed += 1
            if path:
                self.current_file = path

    def set_phase(self, phase: str) -> None:
        with self._lock:
            if self.phase == "scan":
                self.scanned = self.total
            self.phase = phase
            self.total = self.processed = 0
            self.current_file = None

    def add_error(self, message: str) -> None:
        with self._lock:
            self.error_count += 1
            if len(self.errors) < MAX_ERRORS_KEPT:
                self.errors.append(message)

    # --- controle ---------------------------------------------------------
    def try_start(self, music_dir: str, kind: str = "scan") -> bool:
        with self._lock:
            if self.state == "running":
                return False
            self.id = uuid.uuid4().hex
            self.kind = kind
            self.phase = "scan" if kind == "scan" else "duplicates"
            self.scanned = 0
            self.duplicate_groups = self.duplicate_tracks = 0
            self.fingerprint_enabled = False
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
                self.missing = result.get("missing", self.missing)
                self.duplicate_groups = result.get("groups", 0)
                self.duplicate_tracks = result.get("duplicates", 0)
                self.fingerprint_enabled = result.get("fingerprint", False)
            self.phase = None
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
                "kind": self.kind,
                "phase": self.phase,
                "scanned": self.scanned,
                "duplicate_groups": self.duplicate_groups,
                "duplicate_tracks": self.duplicate_tracks,
                "fingerprint_enabled": self.fingerprint_enabled,
                "fatal_error": self.fatal_error,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }


scan_state = ScanState()


def _run(music_dir: str, kind: str, actor: Optional[str] = None) -> None:
    db = SessionLocal()
    try:
        result: Dict[str, Any] = {}
        if kind == "scan":
            result.update(scan_directory(db, music_dir, progress=scan_state))
            scan_state.set_phase("duplicates")
        result.update(detect_duplicates(db, progress=scan_state))
        scan_state.finish(result, None)
        snap = scan_state.snapshot()
        audit.record(
            None, "scan_finished" if kind == "scan" else "duplicates_detected", username=actor,
            target=music_dir,
            detail={k: snap[k] for k in ("added", "updated", "missing", "error_count", "duplicate_groups", "duplicate_tracks")},
        )
    except Exception as e:  # falha geral (ex.: diretório sumiu no meio)
        scan_state.finish(None, str(e))
        audit.record(None, "scan_failed", username=actor, target=music_dir, detail={"error": str(e)})
    finally:
        db.close()


def start_scan(music_dir: str, kind: str = "scan", actor: Optional[str] = None) -> bool:
    """Inicia o job em background (kind: "scan" = scan + duplicatas, "detect" = só duplicatas).

    Retorna False se já houver um job em andamento.
    """
    if not scan_state.try_start(music_dir, kind):
        return False
    threading.Thread(target=_run, args=(music_dir, kind, actor), name=kind, daemon=True).start()
    return True
