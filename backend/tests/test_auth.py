import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_auth_full_flow():
    unique_user = f"user_{uuid.uuid4().hex[:8]}"
    password = "SecretPassword123"

    # 1. Registro de novo usuário
    reg_res = client.post(
        "/api/auth/register",
        json={"username": unique_user, "password": password},
    )
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["username"] == unique_user
    assert user_data["is_active"] is True
    assert "id" in user_data
    assert "password" not in user_data  # Não deve vazar a senha

    # 2. Tentativa de registrar o mesmo usuário (deve falhar)
    dup_res = client.post(
        "/api/auth/register",
        json={"username": unique_user, "password": "AnotherPassword"},
    )
    assert dup_res.status_code == 400

    # 3. Login com senha errada
    wrong_login_res = client.post(
        "/api/auth/login",
        json={"username": unique_user, "password": "WrongPassword"},
    )
    assert wrong_login_res.status_code == 401

    # 4. Login com senha correta (JSON)
    login_res = client.post(
        "/api/auth/login",
        json={"username": unique_user, "password": password},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"
    token = token_data["access_token"]

    # 5. Acesso a /me sem token (deve falhar 401)
    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401

    # 6. Acesso a /me com token inválido (deve falhar 401)
    invalid_me = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer token_invalido_123"},
    )
    assert invalid_me.status_code == 401

    # 7. Acesso a /me com token válido
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["username"] == unique_user
    assert me_data["id"] == user_data["id"]
