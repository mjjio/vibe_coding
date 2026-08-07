from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InitRequest(BaseModel):
    username: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=10, max_length=256)
    bootstrap_token: str = Field(min_length=1, max_length=256)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class CurrentUser(BaseModel):
    id: int
    username: str
    role: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=10, max_length=256)
    role: Literal["admin", "user"] = "user"


class UserStatusUpdate(BaseModel):
    status: Literal["active", "disabled"]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: str
    status: str
    created_at: datetime


class ProjectCreate(BaseModel):
    project_name: str = Field(min_length=1, max_length=200)
    source_type: Literal["local", "git"]
    source_path: str = Field(min_length=1, max_length=1024)
    task_content: str = Field(default="执行完整源码安全评估", max_length=10000)
    isolation_type: Literal["safe_demo", "docker"] = "safe_demo"


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_name: str
    source_type: str
    source_path: str
    task_content: str
    project_status: str
    environment_id: str | None
    created_by: int
    last_started_at: datetime | None
    last_finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class StageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    run_id: str
    stage_name: str
    stage_status: str
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None


class WorkerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: int
    stage_id: int
    worker_role: str
    task_content: str
    task_status: str
    result_summary: str | None
    error_message: str | None
    token_count: int
    started_at: datetime | None
    finished_at: datetime | None


class VulnerabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    vuln_code: str
    vuln_title: str
    risk_level: str
    file_path: str
    line_number: int | None
    condition_text: str
    evidence_text: str
    verify_status: str
    reproduce_steps_text: str
    verify_code_text: str
    tool_name: str
    rule_id: str
    created_at: datetime


class AttackPathItemOut(BaseModel):
    vuln_id: int
    step_order: int
    step_text: str


class AttackPathOut(BaseModel):
    id: int
    path_code: str
    path_title: str
    path_summary: str
    final_impact_text: str
    items: list[AttackPathItemOut]


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    run_id: str
    report_markdown: str
    report_html: str
    created_at: datetime


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    log_level: str
    log_content: str
    created_at: datetime


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    cpu_usage: float
    memory_usage: float
    token_count: int
    recorded_at: datetime


class SystemConfigUpdate(BaseModel):
    max_concurrent_tasks: int = Field(ge=1, le=32)
    default_timeout_seconds: int = Field(ge=10, le=3600)
    retention_days: int = Field(ge=1, le=3650)


class EventEnvelope(BaseModel):
    event_id: str
    event_seq: int
    event_type: str
    project_id: int
    occurred_at: datetime
    payload: dict
