import os
import shutil
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/pytest.db"
os.environ["STORAGE_ROOT"] = "./data/pytest-storage"
os.environ["AUTH_DISABLED"] = "true"
os.environ["MODEL_PROVIDER"] = "demo"
os.environ["DATA_AGENT_ENABLED"] = "false"

# Tests must be repeatable across local runs; stale idempotency keys and files
# from an interrupted run would otherwise change WebSocket behavior.
test_db = Path("./data/pytest.db")
test_storage = Path("./data/pytest-storage")
test_db.unlink(missing_ok=True)
if test_storage.exists():
    shutil.rmtree(test_storage)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
