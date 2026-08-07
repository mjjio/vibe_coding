from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.models import (
    IsolationEnvironment,
    Project,
    ProjectRun,
    RuntimeStage,
    WorkerTask,
)


async def reconcile_interrupted_eager_runs() -> int:
    """Close local background tasks that cannot survive an API process restart."""
    now = datetime.now(UTC)
    repaired = 0
    async with SessionLocal() as db:
        projects = (await db.scalars(select(Project).where(
            Project.project_status == "running"
        ))).all()
        for project in projects:
            runs = (await db.scalars(select(ProjectRun).where(
                ProjectRun.project_id == project.id, ProjectRun.run_status == "running"
            ))).all()
            if not runs:
                continue
            project.project_status = "stopped"
            project.stop_requested = True
            project.last_finished_at = now
            if project.environment_id:
                environment = await db.get(IsolationEnvironment, project.environment_id)
                if environment:
                    environment.status = "stopped"
            for run in runs:
                run.run_status = "stopped"
                run.error_message = "本地开发服务重启，后台评估已安全中止，请重新开始评估。"
                run.finished_at = now
                stages = (await db.scalars(select(RuntimeStage).where(
                    RuntimeStage.run_id == run.id,
                    RuntimeStage.stage_status.in_(("running", "idle")),
                ))).all()
                for stage in stages:
                    stage.stage_status = "stopped"
                    stage.error_message = run.error_message if stage.started_at else None
                    stage.finished_at = now
                workers = (await db.scalars(select(WorkerTask).join(
                    RuntimeStage, RuntimeStage.id == WorkerTask.stage_id
                ).where(RuntimeStage.run_id == run.id,
                        WorkerTask.task_status == "running"))).all()
                for worker in workers:
                    worker.task_status = "stopped"
                    worker.error_message = run.error_message
                    worker.finished_at = now
                repaired += 1
        terminal_workers = (await db.execute(select(WorkerTask, ProjectRun).join(
            RuntimeStage, RuntimeStage.id == WorkerTask.stage_id
        ).join(ProjectRun, ProjectRun.id == RuntimeStage.run_id).where(
            ProjectRun.run_status.in_(("stopped", "failed")),
            WorkerTask.task_status == "running",
        ))).all()
        for worker, run in terminal_workers:
            worker.task_status = "stopped" if run.run_status == "stopped" else "failed"
            worker.error_message = run.error_message
            worker.finished_at = run.finished_at or now
        terminal_stages = (await db.execute(select(RuntimeStage, ProjectRun).join(
            ProjectRun, ProjectRun.id == RuntimeStage.run_id
        ).where(ProjectRun.run_status.in_(("stopped", "failed")),
                RuntimeStage.stage_status.in_(("running", "idle"))))).all()
        for stage, run in terminal_stages:
            stage.stage_status = "stopped" if run.run_status == "stopped" else "failed"
            stage.error_message = run.error_message if stage.started_at else None
            stage.finished_at = run.finished_at or now
        await db.commit()
    return repaired + len(terminal_workers) + len(terminal_stages)
