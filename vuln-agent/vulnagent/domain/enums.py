from enum import StrEnum


class UserRole(StrEnum):
    user = "user"
    admin = "admin"


class ProjectStatus(StrEnum):
    created = "created"
    running = "running"
    completed = "completed"
    failed = "failed"
    stopped = "stopped"


class StageName(StrEnum):
    environment_scan = "environment_scan"
    code_analysis = "code_analysis"
    vulnerability_verify = "vulnerability_verify"
    report_generate = "report_generate"
    done = "done"


class RuntimeStatus(StrEnum):
    idle = "idle"
    running = "running"
    success = "success"
    failed = "failed"
    stopped = "stopped"


class RiskLevel(StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"
