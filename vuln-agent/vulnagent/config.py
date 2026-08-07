from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    app_env: str = "development"
    database_url: str = (
        "mysql+asyncmy://atguigu:CHANGE_ME@192.168.10.150:3306/"
        "customer_service?charset=utf8mb4"
    )
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_task_always_eager: bool = True
    data_root: Path = Path("./data")
    session_ttl_seconds: int = Field(default=28800, ge=300, le=604800)
    bootstrap_token: str = "change-this-bootstrap-token"
    cookie_secure: bool = False
    agent_enabled: bool = False
    model_name: str = ""
    model_base_url: str = ""
    model_api_key: str = ""
    executor_mode: str = "safe_demo"
    semgrep_enabled: bool = False
    trivy_enabled: bool = False
    source_roots: str = str(ROOT_DIR / "examples")
    git_allowed_hosts: str = "github.com,gitlab.com,gitee.com"

    @property
    def allowed_source_roots(self) -> tuple[Path, ...]:
        roots = []
        for item in self.source_roots.split(os.pathsep):
            if not item.strip():
                continue
            path = Path(item).expanduser()
            roots.append((path if path.is_absolute() else ROOT_DIR / path).resolve())
        return tuple(roots)

    @property
    def allowed_git_hosts(self) -> set[str]:
        return {item.strip().lower() for item in self.git_allowed_hosts.split(",") if item.strip()}

    @field_validator("data_root")
    @classmethod
    def safe_data_root(cls, value: Path) -> Path:
        resolved = value if value.is_absolute() else ROOT_DIR / value
        resolved = resolved.resolve()
        if resolved in {ROOT_DIR.resolve(), Path(resolved.anchor), Path.home().resolve()}:
            raise ValueError("DATA_ROOT 不能指向项目根目录、磁盘根目录或用户主目录")
        return resolved


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
