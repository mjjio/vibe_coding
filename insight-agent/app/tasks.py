"""Deprecated compatibility import; use app.infrastructure.task_runtime."""

from app.infrastructure.task_runtime import TaskSupervisor, task_supervisor

__all__ = ["TaskSupervisor", "task_supervisor"]
