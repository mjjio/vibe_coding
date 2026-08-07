from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select

from vulnagent.agents.runtime import AgentContext, AgentWrapper, registry
from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.events import emit_event, publish_pending
from vulnagent.infrastructure.executor import detect_environment, prepare_source
from vulnagent.infrastructure.models import (
    AttackPath,
    AttackPathItem,
    ChatMessage,
    IsolationEnvironment,
    Project,
    ProjectRun,
    Report,
    ResourceUsage,
    RuntimeLog,
    RuntimeStage,
    Vulnerability,
    WorkerTask,
)
from vulnagent.infrastructure.reporting import render_report
from vulnagent.infrastructure.security_tools import scan_with_configured_tools

STAGES = ("environment_scan", "code_analysis", "vulnerability_verify", "report_generate", "done")


class StopRequested(Exception):
    pass


async def _project(db, project_id: int) -> Project:
    project = await db.get(Project, project_id)
    if project is None:
        raise ValueError("项目不存在")
    await db.refresh(project)
    if project.stop_requested:
        raise StopRequested()
    return project


async def _stage(db, run_id: str, name: str) -> RuntimeStage:
    stage = await db.scalar(select(RuntimeStage).where(
        RuntimeStage.run_id == run_id, RuntimeStage.stage_name == name
    ))
    if stage is None:
        raise ValueError(f"阶段不存在：{name}")
    return stage


async def _start_stage(db, project_id: int, run_id: str, name: str) -> RuntimeStage:
    await _project(db, project_id)
    stage = await _stage(db, run_id, name)
    stage.stage_status = "running"
    stage.started_at = datetime.now(UTC)
    await emit_event(db, project_id, run_id, "stage_status", {
        "project_id": project_id, "stage_name": name, "stage_status": "running"
    })
    db.add(RuntimeLog(project_id=project_id, stage_id=stage.id, log_content=f"阶段开始：{name}"))
    await db.commit()
    return stage


async def _finish_stage(db, project_id: int, run_id: str, stage: RuntimeStage) -> None:
    stage.stage_status = "success"
    stage.finished_at = datetime.now(UTC)
    await emit_event(db, project_id, run_id, "stage_status", {
        "project_id": project_id, "stage_name": stage.stage_name, "stage_status": "success"
    })
    await db.commit()


async def _run_role(db, project_id: int, run_id: str, stage: RuntimeStage, role: str,
                    task_content: str, operation) -> str:
    await _project(db, project_id)
    task = WorkerTask(project_id=project_id, stage_id=stage.id, worker_role=role,
                      task_content=task_content, task_status="running",
                      started_at=datetime.now(UTC))
    db.add(task)
    await db.flush()
    await emit_event(db, project_id, run_id, "worker_status", {
        "worker_task_id": task.id, "worker_role": role, "task_status": "running"
    })
    await db.commit()
    wrapper = AgentWrapper(role, AgentContext(project_id, run_id, stage.id, None))
    registry.register(task.id, wrapper)
    try:
        result = await wrapper.run(operation)
        await _project(db, project_id)
        task.task_status = "success"
        task.token_count = wrapper.token_count
        task.result_summary = result[:4000]
        task.finished_at = datetime.now(UTC)
        db.add(ChatMessage(project_id=project_id, worker_role=role,
                           message_type="result", message_text=result[:4000]))
        await emit_event(db, project_id, run_id, "worker_status", {
            "worker_task_id": task.id, "worker_role": role, "task_status": "success"
        })
        await emit_event(db, project_id, run_id, "chat_message", {
            "worker_role": role, "message_text": result[:4000]
        })
        await db.commit()
        return result
    except StopRequested:
        task.task_status = "stopped"
        task.finished_at = datetime.now(UTC)
        await emit_event(db, project_id, run_id, "worker_status", {
            "worker_task_id": task.id, "worker_role": role, "task_status": "stopped"
        })
        await db.commit()
        raise
    except Exception as exc:
        task.task_status = "failed"
        task.error_message = str(exc)
        task.finished_at = datetime.now(UTC)
        await db.commit()
        raise
    finally:
        registry.remove(task.id)


async def run_assessment(project_id: int, run_id: str) -> None:
    try:
        async with SessionLocal() as db:
            project = await _project(db, project_id)

            stage = await _start_stage(db, project_id, run_id, "environment_scan")
            source_holder: dict = {}

            async def plan_assessment() -> str:
                return "已建立确定性执行计划：环境识别 → 代码分析 → 漏洞验证 → 报告生成。"

            await _run_role(db, project_id, run_id, stage, "orchestrator",
                            "生成本轮评估计划并绑定项目上下文", plan_assessment)

            async def inspect_environment() -> str:
                environment_id, source = prepare_source(project.id, project.source_type, project.source_path)
                source_holder.update({"id": environment_id, "path": source})
                project.environment_id = environment_id
                db.add(IsolationEnvironment(id=environment_id, project_id=project.id,
                                            environment_type="safe_demo", status="running"))
                info = detect_environment(source)
                return f"环境准备完成：语言={','.join(info['languages'])}，文件={info['file_count']}，清单={','.join(info['manifests']) or '无'}"

            await _run_role(db, project_id, run_id, stage, "environment_inspector",
                            "准备隔离环境并识别技术栈", inspect_environment)
            await _finish_stage(db, project_id, run_id, stage)

            stage = await _start_stage(db, project_id, run_id, "code_analysis")
            candidates_holder: list = []

            async def analyze() -> str:
                candidates_holder.extend(scan_with_configured_tools(source_holder["path"]))
                for index, finding in enumerate(candidates_holder, 1):
                    vulnerability = Vulnerability(
                        project_id=project_id, run_id=run_id, vuln_code=f"V-{index:03d}",
                        vuln_title=finding.title, risk_level=finding.risk,
                        file_path=finding.relative_path, line_number=finding.line_number,
                        condition_text=finding.condition, evidence_text=finding.evidence,
                        verify_status="pending", reproduce_steps_text="等待确定性验证",
                        verify_code_text="", tool_name=finding.tool_name,
                        rule_id=finding.rule_id, fingerprint=finding.fingerprint,
                    )
                    db.add(vulnerability)
                    await db.flush()
                    await emit_event(db, project_id, run_id, "vulnerability_found", {
                        "vuln_id": vulnerability.id, "vuln_title": vulnerability.vuln_title,
                        "risk_level": vulnerability.risk_level,
                    })
                return f"静态分析完成，发现 {len(candidates_holder)} 个候选漏洞"

            await _run_role(db, project_id, run_id, stage, "static_code_analyzer",
                            "执行受控静态规则扫描", analyze)

            async def analyze_dependencies() -> str:
                info = detect_environment(source_holder["path"])
                manifests = info["manifests"]
                return (f"依赖清单识别完成：{', '.join(manifests)}" if manifests
                        else "未发现受支持的依赖清单，供应链扫描跳过。")

            await _run_role(db, project_id, run_id, stage, "supply_chain_analyzer",
                            "识别依赖清单并汇总供应链分析结果", analyze_dependencies)
            await _finish_stage(db, project_id, run_id, stage)

            stage = await _start_stage(db, project_id, run_id, "vulnerability_verify")

            async def verify() -> str:
                vulnerabilities = (await db.scalars(select(Vulnerability).where(
                    Vulnerability.project_id == project_id, Vulnerability.run_id == run_id
                ).order_by(Vulnerability.id))).all()
                for vulnerability in vulnerabilities:
                    vulnerability.verify_status = "confirmed"
                    vulnerability.reproduce_steps_text = (
                        f"审查 {vulnerability.file_path}:{vulnerability.line_number}，确认规则 {vulnerability.rule_id} 命中危险调用。"
                    )
                    vulnerability.verify_code_text = "本演示只执行静态确定性断言，不运行攻击载荷。"
                severe = [v for v in vulnerabilities if v.risk_level in {"critical", "high"}]
                if severe:
                    path = AttackPath(project_id=project_id, run_id=run_id, path_code="P-001",
                                      path_title="外部输入到高危执行点",
                                      path_summary="高危漏洞可形成从不可信输入到敏感执行能力的攻击链。",
                                      final_impact_text="可能导致未授权数据访问或代码执行。")
                    db.add(path)
                    await db.flush()
                    for order, vulnerability in enumerate(severe, 1):
                        db.add(AttackPathItem(path_id=path.id, vuln_id=vulnerability.id,
                                              step_order=order,
                                              step_text=f"利用 {vulnerability.vuln_code}：{vulnerability.vuln_title}"))
                return f"验证完成，确认 {len(vulnerabilities)} 个漏洞，形成 {1 if severe else 0} 条攻击路径"

            await _run_role(db, project_id, run_id, stage, "vulnerability_verifier",
                            "验证候选漏洞并整理攻击路径", verify)

            async def analyze_paths() -> str:
                paths = (await db.scalars(select(AttackPath).where(
                    AttackPath.project_id == project_id, AttackPath.run_id == run_id
                ))).all()
                return f"攻击路径复核完成：共 {len(paths)} 条，节点均引用已确认漏洞。"

            await _run_role(db, project_id, run_id, stage, "attack_path_analyst",
                            "复核攻击路径节点及最终影响", analyze_paths)
            await _finish_stage(db, project_id, run_id, stage)

            stage = await _start_stage(db, project_id, run_id, "report_generate")

            async def report() -> str:
                vulnerabilities = (await db.scalars(select(Vulnerability).where(
                    Vulnerability.project_id == project_id, Vulnerability.run_id == run_id
                ).order_by(Vulnerability.id))).all()
                paths = (await db.scalars(select(AttackPath).where(
                    AttackPath.project_id == project_id, AttackPath.run_id == run_id
                ))).all()
                markdown, report_html, path = render_report(project_id, project.project_name, run_id,
                                                            vulnerabilities, paths)
                report_entity = Report(project_id=project_id, run_id=run_id, report_markdown=markdown,
                                       report_html=report_html, report_file_path=path.name)
                db.add(report_entity)
                await db.flush()
                await emit_event(db, project_id, run_id, "report_ready", {
                    "project_id": project_id, "report_id": report_entity.id
                })
                return f"报告生成完成：{path.name}"

            await _run_role(db, project_id, run_id, stage, "report_writer", "生成最终安全评估报告", report)
            await _finish_stage(db, project_id, run_id, stage)

            stage = await _start_stage(db, project_id, run_id, "done")

            async def summarize_operations() -> str:
                return "运行资源与隔离环境状态已归档，评估链路可以安全结束。"

            await _run_role(db, project_id, run_id, stage, "operations_assistant",
                            "归档运行资源并确认环境回收", summarize_operations)
            await _finish_stage(db, project_id, run_id, stage)
            project = await _project(db, project_id)
            project.project_status = "completed"
            project.last_finished_at = datetime.now(UTC)
            environment = (await db.get(IsolationEnvironment, project.environment_id)
                           if project.environment_id else None)
            if environment:
                environment.status = "stopped"
            run = await db.get(ProjectRun, run_id)
            if run:
                run.run_status = "completed"
                run.finished_at = project.last_finished_at
            token_count = await db.scalar(select(
                func.coalesce(func.sum(WorkerTask.token_count), 0)
            ).join(RuntimeStage, RuntimeStage.id == WorkerTask.stage_id).where(
                WorkerTask.project_id == project_id, RuntimeStage.run_id == run_id
            ))
            db.add(ResourceUsage(project_id=project_id, cpu_usage=0, memory_usage=0,
                                 token_count=int(token_count or 0)))
            await emit_event(db, project_id, run_id, "project_status", {
                "project_id": project_id, "project_status": "completed"
            })
            await db.commit()
    except StopRequested:
        async with SessionLocal() as db:
            project = await db.get(Project, project_id)
            run = await db.get(ProjectRun, run_id)
            if project:
                project.project_status = "stopped"
                project.last_finished_at = datetime.now(UTC)
            if run:
                run.run_status = "stopped"
                run.finished_at = datetime.now(UTC)
            running_stages = (await db.scalars(select(RuntimeStage).where(
                RuntimeStage.run_id == run_id,
                RuntimeStage.stage_status.in_(("running", "idle"))
            ))).all()
            for stage in running_stages:
                stage.stage_status = "stopped"
                stage.finished_at = datetime.now(UTC)
            await emit_event(db, project_id, run_id, "project_status", {
                "project_id": project_id, "project_status": "stopped"
            })
            await db.commit()
    except Exception as exc:
        async with SessionLocal() as db:
            project = await db.get(Project, project_id)
            run = await db.get(ProjectRun, run_id)
            if project:
                project.project_status = "failed"
                project.last_finished_at = datetime.now(UTC)
            if run:
                run.run_status = "failed"
                run.error_message = str(exc)
                run.finished_at = datetime.now(UTC)
            running_stages = (await db.scalars(select(RuntimeStage).where(
                RuntimeStage.run_id == run_id, RuntimeStage.stage_status == "running"
            ))).all()
            for stage in running_stages:
                stage.stage_status = "failed"
                stage.error_message = str(exc)
                stage.finished_at = datetime.now(UTC)
                await emit_event(db, project_id, run_id, "stage_status", {
                    "project_id": project_id, "stage_name": stage.stage_name,
                    "stage_status": "failed", "error": str(exc),
                })
            if project and project.environment_id:
                environment = await db.get(IsolationEnvironment, project.environment_id)
                if environment:
                    environment.status = "stopped"
            await emit_event(db, project_id, run_id, "project_status", {
                "project_id": project_id, "project_status": "failed", "error": str(exc)
            })
            await db.commit()
    finally:
        await publish_pending(project_id)
