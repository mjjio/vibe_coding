import asyncio
import time
from pathlib import Path

import pytest

from vulnagent.application import services
from vulnagent.infrastructure.executor import SourcePreparationError, prepare_source


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert "VulnAgent" in client.get("/").text


def test_auth_and_complete_assessment(client):
    assert client.get("/api/system/init-status").json() == {"initialized": False}
    init_response = client.post("/api/system/init", json={
        "username": "administrator",
        "password": "SafePassword.123",
        "bootstrap_token": "test-bootstrap-token",
    })
    assert init_response.status_code == 200

    login_response = client.post("/api/system/login", json={
        "username": "administrator", "password": "SafePassword.123"
    })
    assert login_response.status_code == 200
    assert login_response.json()["role"] == "admin"
    assert client.get("/api/system/me").status_code == 200

    source = Path(__file__).resolve().parents[1] / "examples" / "vulnerable_app"
    create_response = client.post("/api/projects", json={
        "project_name": "内置漏洞样例",
        "source_type": "local",
        "source_path": str(source),
        "task_content": "执行完整源码安全评估",
        "isolation_type": "safe_demo",
    })
    assert create_response.status_code == 201, create_response.text
    project_id = create_response.json()["id"]
    assert client.post(f"/api/projects/{project_id}/start").status_code == 200

    deadline = time.monotonic() + 10
    status = "running"
    while time.monotonic() < deadline and status == "running":
        time.sleep(0.1)
        status = client.get(f"/api/projects/{project_id}").json()["project_status"]
    assert status == "completed"

    stages = client.get(f"/api/projects/{project_id}/stages").json()
    assert [stage["stage_status"] for stage in stages] == ["success"] * 5
    workers = client.get(f"/api/projects/{project_id}/workers").json()
    assert {worker["worker_role"] for worker in workers} == {
        "orchestrator", "environment_inspector", "static_code_analyzer",
        "supply_chain_analyzer", "vulnerability_verifier", "attack_path_analyst",
        "report_writer", "operations_assistant",
    }
    vulnerabilities = client.get(f"/api/projects/{project_id}/vulnerabilities").json()
    assert len(vulnerabilities) >= 3
    assert all(item["verify_status"] == "confirmed" for item in vulnerabilities)
    assert client.get(f"/api/projects/{project_id}/attack-paths").json()
    report = client.get(f"/api/projects/{project_id}/report")
    assert report.status_code == 200
    assert "安全评估报告" in report.json()["report_markdown"]
    assert client.get(f"/api/projects/{project_id}/report/download").status_code == 200

    user_response = client.post("/api/system/users", json={
        "username": "analyst", "password": "AnalystPassword.123", "role": "user"
    })
    assert user_response.status_code == 201
    assert len(client.get("/api/system/users").json()) == 2


def test_stop_is_immediate_and_closes_all_stages(client, monkeypatch):
    async def stalled_assessment(_project_id, _run_id):
        await asyncio.sleep(30)

    monkeypatch.setattr(services, "run_assessment", stalled_assessment)
    source = Path(__file__).resolve().parents[1] / "examples" / "vulnerable_app"
    created = client.post("/api/projects", json={
        "project_name": "停止语义测试", "source_type": "local", "source_path": str(source),
        "task_content": "验证立即停止", "isolation_type": "safe_demo",
    })
    assert created.status_code == 201
    project_id = created.json()["id"]
    assert client.post(f"/api/projects/{project_id}/start").status_code == 200
    stopped = client.post(f"/api/projects/{project_id}/stop")
    assert stopped.status_code == 200
    assert stopped.json()["project_status"] == "stopped"
    stages = client.get(f"/api/projects/{project_id}/stages").json()
    assert {stage["stage_status"] for stage in stages} == {"stopped"}


def test_role_permissions(client):
    client.post("/api/system/logout")
    assert client.post("/api/system/login", json={
        "username": "analyst", "password": "AnalystPassword.123"
    }).status_code == 200
    assert client.get("/api/config").status_code == 403
    assert client.get("/api/system/users").status_code == 403


def test_unauthenticated_access_is_rejected(client):
    client.post("/api/system/logout")
    assert client.get("/api/projects").status_code == 401


def test_source_boundaries():
    outside_allowed_roots = Path(__file__).resolve().parent
    with pytest.raises(SourcePreparationError, match="SOURCE_ROOTS"):
        prepare_source(9001, "local", str(outside_allowed_roots))
    with pytest.raises(SourcePreparationError, match="GIT_ALLOWED_HOSTS"):
        prepare_source(9002, "git", "https://127.0.0.1/internal/repository.git")


def test_single_source_file_is_supported():
    source = Path(__file__).resolve().parents[1] / "examples" / "vulnerable_app" / "app.py"
    environment_id, snapshot = prepare_source(9003, "local", str(source))
    assert environment_id.startswith("env-")
    assert (snapshot / "app.py").is_file()
