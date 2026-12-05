import asyncio

from app.core.database import get_session_factory
from app.modules.incidents.service import run_incident_investigation
from app.workers.celery_app import celery_app


@celery_app.task(name="opsmind.investigate_incident", bind=True, max_retries=2)
def investigate_incident_task(
    self, incident_id: str, environment_name: str = "development", services: list[str] | None = None
):
    async def _run():
        factory = get_session_factory()
        async with factory() as db:
            return await run_incident_investigation(
                db, incident_id, environment_name=environment_name, affected_services=services
            )

    return asyncio.run(_run())
