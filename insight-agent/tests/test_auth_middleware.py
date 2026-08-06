from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.security import auth_middleware
from app.application.errors import AuthError


class RejectingAuth:
    async def authenticate(self, _: str):
        raise AuthError("缺少访问令牌")


def test_authentication_failure_from_middleware_returns_401():
    app = FastAPI()
    app.state.services = SimpleNamespace(auth=RejectingAuth())
    app.middleware("http")(auth_middleware)

    @app.get("/api/private")
    async def private():
        return {"unexpected": True}

    response = TestClient(app).get("/api/private")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
