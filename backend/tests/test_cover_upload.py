import os
import struct
import zlib

from fastapi.testclient import TestClient

from app import models
from app.database import SessionLocal
from app.main import app

client = TestClient(app)


def _png() -> bytes:
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"\x00\xff\x00\x00"
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _album():
    db = SessionLocal()
    try:
        a = models.Album(titulo="Capa Teste")
        db.add(a)
        db.commit()
        return a.id
    finally:
        db.close()


def test_upload_replace_and_remove_cover():
    aid = _album()
    assert client.get(f"/api/albums/{aid}/cover").status_code == 404
    r = client.put(f"/api/albums/{aid}/cover", content=_png(), headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 204
    got = client.get(f"/api/albums/{aid}/cover")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png" and got.content == _png()
    assert client.delete(f"/api/albums/{aid}/cover").status_code == 204
    assert client.get(f"/api/albums/{aid}/cover").status_code == 404
    db = SessionLocal()
    try:
        acts = {a.action for a in db.query(models.AuditLog).filter(models.AuditLog.target.like(f"#{aid} %"))}
    finally:
        db.close()
    assert {"cover_updated", "cover_removed"} <= acts


def test_rejects_non_images_oversize_and_unknown_album():
    aid = _album()
    assert client.put(f"/api/albums/{aid}/cover", content=b"<html>nope</html>").status_code == 422
    assert client.put(f"/api/albums/{aid}/cover", content=b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024)).status_code == 413
    assert client.put("/api/albums/999999/cover", content=_png()).status_code == 404
    assert client.delete("/api/albums/999999/cover").status_code == 404
