from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime

from sqlalchemy import func, select

from vulnagent.config import get_settings
from vulnagent.domain.schemas import ProjectCreate, SystemConfigUpdate, UserCreate
from vulnagent.infrastructure.auth import hash_password, verify_password
from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.events import emit_event
from vulnagent.infrastructure.models import (
    AttackPath,
    AttackPathItem,
    IsolationEnvironment,
    Project,
    ProjectRun,
    Report,
    ResourceUsage,
    RuntimeLog,
    RuntimeStage,
    SystemConfig,
    User,
    Vulnerability,
    WorkerTask,
)
from vulnagent.infrastructure.storage import storage
from vulnagent.orchestration.runner import STAGES, run_assessment


class ApplicationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def initialize_system(username: str, password: str, bootstrap_token: str) -> User:
    if not secrets.compare_digest(bootstrap_token, get_settings().bootstrap_token):
        raise ApplicationError("初始化令牌无效", 403)
    async with SessionLocal() as db:
        if (await db.scalar(select(func.count(User.id)))) > 0:
            raise ApplicationError("系统已经初始化", 409)
        user = User(username=username, password_hash=hash_password(password), role="admin")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


async def authenticate(username: str, password: str) -> User:
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.username == username))
        if user is None or user.status != "active" or not verify_password(user.password_hash, password):
            raise ApplicationError("用户名或密码错误", 401)
        return user


def require_admin(user: User) -> None:
    if user.role != "admin":
        raise ApplicationError("需要管理员权限", 403)


async def list_users(user: User) -> list[User]:
    require_admin(user)
    async with SessionLocal() as db:
        return list((await db.scalars(select(User).order_by(User.created_at))).all())


async def create_user(user: User, body: UserCreate) -> User:
    require_admin(user)
    async with SessionLocal() as db:
        if await db.scalar(select(User).where(User.username == body.username)):
            raise ApplicationError("用户名已存在", 409)
        created = User(username=body.username, password_hash=hash_password(body.password),
                       role=body.role, status="active")
        db.add(created)
        await db.commit()
        await db.refresh(created)
        return created


async def update_user_status(user: User, user_id: int, status: str) -> User:
    require_admin(user)
    if user.id == user_id and status == "disabled":
        raise ApplicationError("不能停用当前登录账户", 409)
    async with SessionLocal() as db:
        target = await db.get(User, user_id)
        if target is None:
            raise ApplicationError("用户不存在", 404)
        target.status = status
        await db.commit()
        await db.refresh(target)
        return target


async def _owned(db, project_id: int, user: User) -> Project:
    project = await db.get(Project, project_id)
    if project is None or (user.role != "admin" and project.created_by != user.id):
        raise ApplicationError("项目不存在或无权访问", 404)
    return project


async def create_project(user: User, body: ProjectCreate) -> Project:
    async with SessionLocal() as db:
        duplicate = await db.scalar(select(Project).where(
            Project.created_by == user.id, Project.project_name == body.project_name
        ))
        if duplicate:
            raise ApplicationError("项目名称已存在", 409)
        project = Project(**body.model_dump(exclude={"isolation_type"}), created_by=user.id)
        db.add(project)
        await db.commit()
        await db.refresh(project)
        for kind in storage.kinds:
            storage.project_dir(kind, project.id)
        return project


async def list_projects(user: User) -> list[Project]:
    async with SessionLocal() as db:
        statement = select(Project).order_by(Project.updated_at.desc())
        if user.role != "admin":
            statement = statement.where(Project.created_by == user.id)
        return list((await db.scalars(statement)).all())


async def get_project(user: User, project_id: int) -> Project:
    async with SessionLocal() as db:
        return await _owned(db, project_id, user)


async def _latest_run_id(db, project_id: int) -> str | None:
    return await db.scalar(select(ProjectRun.id).where(ProjectRun.project_id == project_id)
                           .order_by(ProjectRun.started_at.desc()).limit(1))


async def start_project(user: User, project_id: int) -> tuple[Project, str]:
    async with SessionLocal() as db:
        project = await _owned(db, project_id, user)
        if project.project_status == "running":
            raise ApplicationError("项目正在运行", 409)
        now = datetime.now(UTC)
        run = ProjectRun(project_id=project.id, run_status="running", started_at=now)
        db.add(run)
        await db.flush()
        for name in STAGES:
            db.add(RuntimeStage(project_id=project.id, run_id=run.id, stage_name=name,
                                stage_status="idle"))
        project.project_status = "running"
        project.stop_requested = False
        project.last_started_at = now
        await emit_event(db, project.id, run.id, "project_status", {
            "project_id": project.id, "project_status": "running"
        })
        await db.commit()
        await db.refresh(project)
        run_id = run.id
    if get_settings().celery_task_always_eager:
        asyncio.create_task(run_assessment(project_id, run_id))
    else:
        from vulnagent.orchestration.celery_app import run_assessment_task

        run_assessment_task.delay(project_id, run_id)
    return project, run_id


async def stop_project(user: User, project_id: int) -> Project:
    async with SessionLocal() as db:
        project = await _owned(db, project_id, user)
        if project.project_status != "running":
            raise ApplicationError("项目当前不在运行", 409)
        now = datetime.now(UTC)
        project.stop_requested = True
        project.project_status = "stopped"
        project.last_finished_at = now
        run_id = await _latest_run_id(db, project_id)
        if run_id:
            run = await db.get(ProjectRun, run_id)
            if run and run.run_status == "running":
                run.run_status = "stopped"
                run.finished_at = now
            running_stages = (await db.scalars(select(RuntimeStage).where(
                RuntimeStage.run_id == run_id,
                RuntimeStage.stage_status.in_(("running", "idle"))
            ))).all()
            for stage in running_stages:
                stage.stage_status = "stopped"
                stage.finished_at = now
                await emit_event(db, project_id, run_id, "stage_status", {
                    "project_id": project_id, "stage_name": stage.stage_name,
                    "stage_status": "stopped",
                })
            running_workers = (await db.scalars(select(WorkerTask).join(
                RuntimeStage, RuntimeStage.id == WorkerTask.stage_id
            ).where(RuntimeStage.run_id == run_id, WorkerTask.task_status == "running"))).all()
            for worker in running_workers:
                worker.task_status = "stopped"
                worker.finished_at = now
                await emit_event(db, project_id, run_id, "worker_status", {
                    "worker_task_id": worker.id, "worker_role": worker.worker_role,
                    "task_status": "stopped",
                })
            await emit_event(db, project_id, run_id, "project_status", {
                "project_id": project_id, "project_status": "stopped"
            })
        if project.environment_id:
            environment = await db.get(IsolationEnvironment, project.environment_id)
            if environment:
                environment.status = "stopped"
        await db.commit()
        await db.refresh(project)
        return project


async def delete_project(user: User, project_id: int) -> None:
    async with SessionLocal() as db:
        project = await _owned(db, project_id, user)
        if project.project_status == "running":
            raise ApplicationError("请先停止运行中的项目", 409)
        await db.delete(project)
        await db.commit()
    storage.delete_project(project_id)


async def project_stages(user: User, project_id: int) -> list[RuntimeStage]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        run_id = await _latest_run_id(db, project_id)
        if not run_id:
            return []
        return list((await db.scalars(select(RuntimeStage).where(RuntimeStage.run_id == run_id)
                                      .order_by(RuntimeStage.id))).all())


async def project_workers(user: User, project_id: int) -> list[WorkerTask]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        run_id = await _latest_run_id(db, project_id)
        if not run_id:
            return []
        return list((await db.scalars(select(WorkerTask).join(
            RuntimeStage, RuntimeStage.id == WorkerTask.stage_id
        ).where(WorkerTask.project_id == project_id, RuntimeStage.run_id == run_id)
                                      .order_by(WorkerTask.started_at.desc()))).all())


async def project_vulnerabilities(user: User, project_id: int) -> list[Vulnerability]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        run_id = await _latest_run_id(db, project_id)
        if not run_id:
            return []
        return list((await db.scalars(select(Vulnerability).where(
            Vulnerability.project_id == project_id, Vulnerability.run_id == run_id)
                                      .order_by(Vulnerability.id))).all())


async def project_attack_paths(user: User, project_id: int) -> list[dict]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        run_id = await _latest_run_id(db, project_id)
        if not run_id:
            return []
        paths = (await db.scalars(select(AttackPath).where(
            AttackPath.project_id == project_id, AttackPath.run_id == run_id)
                                  .order_by(AttackPath.id))).all()
        output = []
        for path in paths:
            items = (await db.execute(select(AttackPathItem, Vulnerability).join(
                Vulnerability, Vulnerability.id == AttackPathItem.vuln_id
            ).where(AttackPathItem.path_id == path.id).order_by(AttackPathItem.step_order))).all()
            output.append({"id": path.id, "path_code": path.path_code, "path_title": path.path_title,
                           "path_summary": path.path_summary, "final_impact_text": path.final_impact_text,
                           "items": [{"vuln_id": vuln.id, "step_order": item.step_order,
                                      "step_text": item.step_text} for item, vuln in items]})
        return output


async def project_report(user: User, project_id: int) -> Report:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        report = await db.scalar(select(Report).where(Report.project_id == project_id)
                                 .order_by(Report.created_at.desc()).limit(1))
        if report is None:
            raise ApplicationError("报告尚未生成", 404)
        return report


async def project_logs(user: User, project_id: int) -> list[RuntimeLog]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        return list((await db.scalars(select(RuntimeLog).where(RuntimeLog.project_id == project_id)
                                      .order_by(RuntimeLog.id.desc()).limit(500))).all())[::-1]


async def project_resources(user: User, project_id: int) -> list[ResourceUsage]:
    async with SessionLocal() as db:
        await _owned(db, project_id, user)
        return list((await db.scalars(select(ResourceUsage).where(ResourceUsage.project_id == project_id)
                                      .order_by(ResourceUsage.recorded_at))).all())


async def read_configs(user: User) -> dict:
    require_admin(user)
    async with SessionLocal() as db:
        rows = (await db.scalars(select(SystemConfig))).all()
        return {row.config_key: row.config_value for row in rows}


async def update_configs(user: User, body: SystemConfigUpdate) -> dict:
    require_admin(user)
    async with SessionLocal() as db:
        for key, value in body.model_dump().items():
            row = await db.scalar(select(SystemConfig).where(SystemConfig.config_key == key))
            if row:
                row.config_value = str(value)
            else:
                db.add(SystemConfig(config_key=key, config_value=str(value)))
        await db.commit()
    return body.model_dump()
