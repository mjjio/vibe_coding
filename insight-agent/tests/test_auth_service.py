from fastapi.testclient import TestClient

from services.auth_service.main import app


def test_login_cookie_and_token_introspection(monkeypatch):
    monkeypatch.setenv("AUTH_ADMIN_USERNAME", "test-admin")
    monkeypatch.setenv("AUTH_ADMIN_PASSWORD", "Correct.123")
    client = TestClient(app)

    denied = client.post("/api/login", json={"username": "test-admin", "password": "wrong"})
    assert denied.status_code == 401

    logged_in = client.post(
        "/api/login", json={"username": "test-admin", "password": "Correct.123"}
    )
    assert logged_in.status_code == 200
    assert logged_in.json()["user"]["role"] == "system_admin"
    assert client.cookies.get("access_token")

    current = client.get("/api/me")
    assert current.status_code == 200
    assert current.json()["username"] == "test-admin"

    token = client.cookies["access_token"]
    checked = client.post("/api/introspection", headers={"Authorization": f"Bearer {token}"})
    assert checked.json()["active"] is True

    client.post("/api/logout")
    assert client.get("/api/me").status_code == 401
