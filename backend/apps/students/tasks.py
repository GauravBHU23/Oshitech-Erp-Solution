from datetime import timedelta

from celery import shared_task
from django.db import OperationalError
from django.utils import timezone


@shared_task(
    ignore_result=True,
    acks_late=True,
    reject_on_worker_lost=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def create_student_import(job_id, school_id, encrypted_payload):
    from .bulk_import import _create_all, _decrypt_import_payload

    payload = _decrypt_import_payload(encrypted_payload)
    _create_all(job_id, school_id, payload, background=True, raise_on_error=True)


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def purge_expired_import_credentials():
    from .models import StudentImportJob

    cutoff = timezone.now() - timedelta(hours=24)
    batch = []
    qs = StudentImportJob.objects.filter(
        status=StudentImportJob.Status.DONE, created_at__lt=cutoff
    ).only("pk", "credentials")
    for job in qs.iterator(chunk_size=200):
        if job.credentials:
            job.credentials = []
            batch.append(job)
        if len(batch) >= 200:
            StudentImportJob.objects.bulk_update(batch, ["credentials"], batch_size=200)
            batch.clear()
    if batch:
        StudentImportJob.objects.bulk_update(batch, ["credentials"], batch_size=200)
