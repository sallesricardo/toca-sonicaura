import json
import tempfile
import uuid
from datetime import datetime, timezone

from app import models
from app.database import SessionLocal
from app.services import scan_manager
from app.services.scan_manager import ScanState
from tests.test_duplicates import write_wav
from tests.test_trash import client, scan


def _rows():
    db = SessionLocal()
    try:
        return db.query(models.ScanRun).order_by(models.ScanRun.started_at.desc()).all()
    finally:
        db.close()


def test_finished_scan_is_saved_in_the_database():
    d = tempfile.mkdtemp()
    write_wav(f"{d}/a.wav", value=1000)
    st = scan(d)
    row = next(r for r in _rows() if r.id == st["id"])
    assert row.state == "completed" and row.added == 1 and row.finished_at is not None
    assert json.loads(row.errors) == []


def test_running_scan_found_at_startup_becomes_failed():
    run_id = uuid.uuid4().hex
    db = SessionLocal()
    try:
        db.add(models.ScanRun(
            id=run_id, kind="scan", state="running", phase="scan", total=100, processed=40,
            music_dir="/x", errors=json.dumps(["erro antigo"]),
            started_at=datetime.now(timezone.utc),
        ))
        db.commit()
    finally:
        db.close()

    fresh = ScanState()  # o processo novo, sem memória do anterior
    fresh.load_last()
    snap = fresh.snapshot()
    assert snap["id"] == run_id and snap["processed"] == 40 and snap["errors"] == ["erro antigo"]
    assert snap["state"] == "failed" and snap["fatal_error"] == scan_manager.INTERRUPTED_MSG
    assert snap["finished_at"] is not None
    assert next(r for r in _rows() if r.id == run_id).state == "failed"  # e já ficou gravado


def test_only_recent_runs_are_kept(monkeypatch):
    monkeypatch.setattr(scan_manager, "RUNS_KEPT", 3)
    s = ScanState()
    for _ in range(6):
        assert s.try_start("/x")
        s.finish({}, None)
    assert len(_rows()) <= 3
