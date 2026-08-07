from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from vulnagent.api.dependencies import current_user
from vulnagent.application import services
from vulnagent.application.services import ApplicationError
from vulnagent.domain.schemas import (
    AttackPathOut,
    LogOut,
    ProjectCreate,
    ProjectOut,
    ReportOut,
    ResourceOut,
    StageOut,
    VulnerabilityOut,
    WorkerOut,
)
from vulnagent.infrastructure.models import User
from vulnagent.infrastructure.storage import storage

router = APIRouter(prefix="/api/projects", tags=["projects"])


def translate(exc: ApplicationError) -> HTTPException:
    return HTTPException(exc.status_code, exc.message)


@router.post("", response_model=ProjectOut, status_code=201)
async def create(body: ProjectCreate, user: User = Depends(current_user)):
    try:
        return await services.create_project(user, body)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("", response_model=list[ProjectOut])
async def listing(user: User = Depends(current_user)):
    return await services.list_projects(user)


@router.get("/{project_id}", response_model=ProjectOut)
async def detail(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.get_project(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.post("/{project_id}/start")
async def start(project_id: int, user: User = Depends(current_user)):
    try:
        project, run_id = await services.start_project(user, project_id)
        return {"project_id": project.id, "project_status": project.project_status, "run_id": run_id}
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.post("/{project_id}/stop", response_model=ProjectOut)
async def stop(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.stop_project(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.delete("/{project_id}", status_code=204)
async def remove(project_id: int, user: User = Depends(current_user)):
    try:
        await services.delete_project(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/stages", response_model=list[StageOut])
async def stages(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_stages(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/workers", response_model=list[WorkerOut])
async def workers(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_workers(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/vulnerabilities", response_model=list[VulnerabilityOut])
async def vulnerabilities(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_vulnerabilities(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/attack-paths", response_model=list[AttackPathOut])
async def attack_paths(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_attack_paths(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/report", response_model=ReportOut)
async def report(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_report(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/report/download")
async def report_download(project_id: int, user: User = Depends(current_user)):
    try:
        entity = await services.project_report(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc
    path = storage.project_dir("reports", project_id) / entity.report_file_path
    if not path.is_file() or storage.project_dir("reports", project_id) not in path.resolve().parents:
        raise HTTPException(404, "报告文件不存在")
    return FileResponse(path, filename=f"security-report-{project_id}.md")


@router.get("/{project_id}/logs", response_model=list[LogOut])
async def logs(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_logs(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc


@router.get("/{project_id}/resources", response_model=list[ResourceOut])
async def resources(project_id: int, user: User = Depends(current_user)):
    try:
        return await services.project_resources(user, project_id)
    except ApplicationError as exc:
        raise translate(exc) from exc
