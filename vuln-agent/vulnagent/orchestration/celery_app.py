from celery import Celery

from vulnagent.config import get_settings

settings = get_settings()
celery_app = Celery("vulnagent", broker=settings.celery_broker_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


@celery_app.task(name="vulnagent.run_assessment")
def run_assessment_task(project_id: int, run_id: str) -> None:
    import asyncio

    from vulnagent.infrastructure.database import close_database
    from vulnagent.orchestration.runner import run_assessment

    async def execute() -> None:
        try:
            await run_assessment(project_id, run_id)
        finally:
            await close_database()

    asyncio.run(execute())
