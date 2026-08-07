from __future__ import annotations

import shutil
from pathlib import Path

from vulnagent.config import get_settings


class ProjectStorage:
    kinds = ("sources", "runtime_logs", "reports", "workspace")

    def __init__(self) -> None:
        self.root = get_settings().data_root

    def project_dir(self, kind: str, project_id: int) -> Path:
        if kind not in self.kinds:
            raise ValueError("未知存储目录")
        base = (self.root / kind).resolve()
        target = (base / str(project_id)).resolve()
        if base not in target.parents:
            raise ValueError("非法项目路径")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def delete_project(self, project_id: int) -> None:
        for kind in self.kinds:
            target = (self.root / kind / str(project_id)).resolve()
            base = (self.root / kind).resolve()
            if target.exists() and base in target.parents:
                shutil.rmtree(target)


storage = ProjectStorage()
