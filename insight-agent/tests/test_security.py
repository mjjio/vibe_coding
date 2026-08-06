import pytest

from app.errors import AppError
from app.storage import storage_service


def test_storage_rejects_path_traversal():
    with pytest.raises(AppError):
        storage_service.resolve_relative("uploads", 1, 1, "../../outside.txt")


def test_storage_roots_are_separate():
    roots = {storage_service.conversation_dir(kind, 1, 999).parents[2].name
             for kind in ("uploads", "exports", "workspace")}
    assert roots == {"pytest-storage"}
