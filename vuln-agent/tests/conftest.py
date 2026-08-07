import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_DB = PROJECT_ROOT / "data" / "test-vulnagent.db"
TEST_DATA = PROJECT_ROOT / "data" / "test-runtime"

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/test-vulnagent.db"
os.environ["DATA_ROOT"] = str(TEST_DATA)
os.environ["BOOTSTRAP_TOKEN"] = "test-bootstrap-token"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["AGENT_ENABLED"] = "false"

from vulnagent.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    TEST_DB.parent.mkdir(parents=True, exist_ok=True)
    TEST_DB.unlink(missing_ok=True)
    with TestClient(app) as test_client:
        yield test_client
