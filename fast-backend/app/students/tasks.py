"""Port of backend/apps/students/tasks.py's purge_expired_import_credentials.
create_student_import is NOT ported as a separate task — fast-backend already
runs the equivalent work via FastAPI's BackgroundTasks at upload time
(app/students/router.py's bulk_import_students -> bulk.create_all), so there is
no separate queued-job path that needs a background-worker entrypoint."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import async_session_maker
from app.students.models import StudentImportJob

log = logging.getLogger(__name__)

IMPORT_CREDENTIAL_PURGE_INTERVAL_SECONDS = 3600


async def purge_expired_import_credentials(db: AsyncSession) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    jobs = (
        await db.execute(select(StudentImportJob).where(StudentImportJob.status == "done", StudentImportJob.created_at < cutoff))
    ).scalars().all()
    for job in jobs:
        if job.credentials:
            job.credentials = []
    await db.commit()


async def run_import_credential_purge_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await purge_expired_import_credentials(db)
        except Exception:
            log.exception("Student import credential purge failed")
        await asyncio.sleep(IMPORT_CREDENTIAL_PURGE_INTERVAL_SECONDS)
