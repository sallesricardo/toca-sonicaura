"""Estatísticas para a administração: só leitura (o acesso só de admin está em test_roles_scope)."""
import uuid

from fastapi.testclient import TestClient

from app.main import app
from tests.test_track_info import _track
from tests.test_users import make_user

client = TestClient(app)


def test_stats_shape_and_counts():
    admin = make_user(role="admin")
    tag = uuid.uuid4().hex[:6]
    before = client.get("/api/admin/stats", headers=admin["headers"]).json()
    _track(f"/nao/st-{tag}.mp3")
    r = client.get("/api/admin/stats", headers=admin["headers"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["biblioteca"]["arquivos"] == before["biblioteca"]["arquivos"] + 1
    assert d["banco"]["motor"] in ("sqlite", "postgresql")
    tables = {t["tabela"]: t["registros"] for t in d["banco"]["tabelas"]}
    assert {"tracks", "users", "user_queues", "track_plays", "licenses"} <= set(tables)
    assert d["banco"]["total_registros"] == sum(tables.values())
    assert tables["tracks"] >= d["biblioteca"]["arquivos"]
    assert d["uso"]["usuarios"] >= 1 and d["uso"]["administradores"] >= 1
    assert d["armazenamento"]["disco_total_bytes"] is None or d["armazenamento"]["disco_total_bytes"] > 0
    assert isinstance(d["formatos"], list) and isinstance(d["decadas"], list) and len(d["artistas"]) <= 10
