"""Infrastructure configuration loader."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from omegaconf import OmegaConf
from pydantic import BaseModel, ConfigDict, Field

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env", override=False)


class AuthConfig(BaseModel):
    disabled: bool = True
    base_url: str
    introspection_path: str = "/api/introspection"
    demo_user_id: int = 1
    demo_username: str = "admin"
    demo_role: str = "system_admin"


class DataAgentConfig(BaseModel):
    base_url: str
    query_path: str = "/api/query"
    timeout_seconds: int = Field(default=30, ge=1, le=300)
    enabled: bool = False


class ModelConfig(BaseModel):
    provider: str = "demo"
    model: str
    base_url: str = ""
    api_key: str = ""
    max_input_tokens: int = Field(default=32768, ge=4096)


class StorageConfig(BaseModel):
    root: Path = Path("./data")
    max_file_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    max_conversation_bytes: int = Field(default=500 * 1024 * 1024, ge=1)


class RuntimeConfig(BaseModel):
    websocket_token_ttl_seconds: int = Field(default=30, ge=5, le=300)
    max_task_seconds: int = Field(default=600, ge=10)
    max_tool_seconds: int = Field(default=60, ge=1)
    max_concurrent_tasks: int = Field(default=4, ge=1, le=64)


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    app_name: str = "insight-agent"
    environment: str = "development"
    host: str = "0.0.0.0"
    port: int = 7300
    database_url: str
    redis_url: str
    auth: AuthConfig
    data_agent: DataAgentConfig
    model: ModelConfig
    storage: StorageConfig = StorageConfig()
    runtime: RuntimeConfig = RuntimeConfig()
    cors_origins: list[str] = []


def _resolve_storage_root(value: Path) -> Path:
    root = value if value.is_absolute() else ROOT_DIR / value
    resolved = root.resolve()
    forbidden = {Path(resolved.anchor), Path.home().resolve(), ROOT_DIR.resolve()}
    if resolved in forbidden:
        raise ValueError(f"Unsafe storage root: {resolved}")
    return resolved


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    config_path = ROOT_DIR / "configs" / "config.yml"
    raw = OmegaConf.load(config_path)
    OmegaConf.resolve(raw)
    data = OmegaConf.to_container(raw, resolve=True)
    settings = Settings.model_validate(data)
    storage = settings.storage.model_copy(update={"root": _resolve_storage_root(settings.storage.root)})
    return settings.model_copy(update={"storage": storage})


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
