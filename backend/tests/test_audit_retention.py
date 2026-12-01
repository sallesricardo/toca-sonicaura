import csv
import io
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app
from app.services import audit as audit_service
from tests.test_users import admin, make_user  # noqa: F401  (fixture admin)

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_audit():
    db = SessionLocal()
    try:
        db.query(models.AuditLog).delete()
        db.commit()
    finally:
        db.close()


def _add(action, days_ago, username="ana", target="t", detail=None):
    db = SessionLocal()
    try:
        db.add(models.AuditLog(
            action=action, username=username, target=target, detail=detail,
            created_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
        ))
        db.commit()
    finally:
        db.close()


def _count(action=None):
    db = SessionLocal()
    try:
        q = db.query(models.AuditLog)
        if action:
            q = q.filter(models.AuditLog.action == action)
        return q.count()
    finally:
        db.close()


def test_purge_uses_separate_windows_for_plays_and_others():
    _add("track_played", 100); _add("track_played", 10)
    _add("login_success", 400); _add("login_success", 100)
    db = SessionLocal()
    try:
        assert audit_service.purge(db, 90, 365) == {"plays": 1, "others": 1}
    finally:
        db.close()
    assert _count("track_played") == 1 and _count("login_success") == 1


def test_zero_keeps_forever_and_dry_run_does_not_delete():
    _add("track_played", 1000); _add("login_success", 1000)
    db = SessionLocal()
    try:
        assert audit_service.purge(db, 0, 0) == {"plays": 0, "others": 0}
        assert audit_service.purge(db, 90, 365, dry_run=True) == {"plays": 1, "others": 1}
    finally:
        db.close()
    assert _count() == 2


def test_run_retention_leaves_a_trace(monkeypatch):
    _add("track_played", 200)
    assert audit_service.run_retention() == {"plays": 1, "others": 0}
    db = SessionLocal()
    try:
        row = db.query(models.AuditLog).filter_by(action="audit_purged").one()
        assert row.username is None and json.loads(row.detail)["faixas_tocadas"] == 1
    finally:
        db.close()
    assert audit_service.run_retention() == {"plays": 0, "others": 0}
    assert _count("audit_purged") == 1  # nada apagado, nada registrado


def test_endpoints_are_admin_only():
    plain = make_user("user")
    for method, path in (("GET", "/api/audit/summary"), ("GET", "/api/audit/export"),
                         ("POST", "/api/audit/purge")):
        r = client.request(method, path, headers=plain["headers"], json={"older_than_days": 1} if method == "POST" else None)
        assert r.status_code in (401, 403), (path, r.status_code)


def test_summary(admin):
    _add("track_played", 5); _add("login_success", 2)
    d = client.get("/api/audit/summary", headers=admin["headers"]).json()
    assert d["total"] >= 2 and d["by_action"]["track_played"] == 1
    assert d["play_retention_days"] == 90 and d["retention_days"] == 365 and d["oldest"]


def test_manual_purge_previews_then_deletes_and_records(admin):
    _add("track_played", 40); _add("track_played", 5); _add("login_success", 40)
    h = admin["headers"]
    r = client.post("/api/audit/purge", json={"older_than_days": 30}, headers=h).json()
    assert r == {"plays": 1, "others": 0, "deleted": False} and _count("track_played") == 2
    r = client.post("/api/audit/purge", json={"older_than_days": 30, "dry_run": False}, headers=h).json()
    assert r["deleted"] and r["plays"] == 1 and _count("track_played") == 1 and _count("login_success") == 2  # +1 do login do admin
    r = client.post("/api/audit/purge", json={"older_than_days": 30, "scope": "all", "dry_run": False}, headers=h).json()
    assert r["others"] == 1 and _count("login_success") == 1
    db = SessionLocal()
    try:
        assert db.query(models.AuditLog).filter_by(action="audit_purged", username=admin["username"]).count() == 2
    finally:
        db.close()
    assert client.post("/api/audit/purge", json={"older_than_days": 0}, headers=h).status_code == 422


def test_export_csv_and_formula_injection(admin):
    _add("login_success", 1, username="=cmd|x", target="ação, com vírgula", detail=json.dumps({"a": 1}))
    _add("track_played", 1)
    r = client.get("/api/audit/export?action=login_success&q=cmd", headers=admin["headers"])
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"] and ".csv" in r.headers["content-disposition"]
    assert r.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0] == ["id", "data_hora_utc", "usuario", "acao", "alvo", "detalhe", "ip"]
    assert len(rows) == 2 and rows[1][2] == "'=cmd|x" and rows[1][4] == "ação, com vírgula"


def test_export_json(admin):
    _add("track_played", 3, detail=json.dumps({"x": 1}))
    r = client.get("/api/audit/export?formato=json", headers=admin["headers"])
    data = r.json()
    assert ".json" in r.headers["content-disposition"] and [d for d in data if d["acao"] == "track_played"][0]["detalhe"] == {"x": 1}
