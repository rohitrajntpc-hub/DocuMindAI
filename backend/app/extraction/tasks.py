import logging
from datetime import timedelta
from uuid import UUID

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.documents.storage import LocalStorage
from app.extraction.celery_app import celery
from app.extraction.gemini_queue import provider_slot
from app.extraction.jobs import MAX_ATTEMPTS, available, claim, finish
from app.extraction.models import ProcessingJob
from app.extraction.providers import GeminiProvider, LLMProvider, LocalProvider, redact
from app.extraction.text import ExtractionError, OcrTimeout
from app.extraction.workflow import run
from app.identity.models import Organization
from app.identity.repository import engine
from app.identity.security import utcnow
from app.reporting.notifications import send_pending
from app.settings import Settings

LOGGER = logging.getLogger(__name__)


def scan() -> None:
    now = utcnow()
    with Session(engine(), expire_on_commit=False) as db:
        jobs = list(
            db.scalars(
                select(ProcessingJob)
                .where(
                    available(),
                    or_(
                        ProcessingJob.last_dispatched_at.is_(None),
                        ProcessingJob.last_dispatched_at <= now - timedelta(seconds=30),
                    ),
                )
                .order_by(ProcessingJob.available_at)
                .limit(20)
                .with_for_update(skip_locked=True)
            )
        )
        for job in jobs:
            job.last_dispatched_at = now
        db.commit()
    for job in jobs:
        queued_process.delay(str(job.id), str(job.organization_id))


def process(job_id: str, org_id: str) -> None:
    identity, organization_id = UUID(job_id), UUID(org_id)
    config = Settings()
    with Session(engine(), expire_on_commit=False) as db:
        claimed = claim(db, identity, organization_id)
        if claimed is None:
            return
        job, version = claimed
        if job.lease_id is None:
            return
        lease_id = job.lease_id
        organization = db.get_one(Organization, organization_id)
        opted_in = organization.external_ai_enabled
        provider: LLMProvider = LocalProvider()
        if opted_in and config.gemini_model and config.gemini_api_key.get_secret_value():
            provider = GeminiProvider(
                config.gemini_api_key.get_secret_value(),
                config.gemini_model,
                redact,
                slot=lambda: provider_slot(config.redis_url, config.gemini_concurrency),
            )
    try:
        path = LocalStorage(config.document_storage).path(version.storage_key)
    except ValueError:
        with Session(engine()) as db:
            finish(db, identity, organization_id, lease_id, error="invalid_storage_key")
        return
    try:
        result = run(path, version.mime_type, provider)
    except ExtractionError as exc:
        with Session(engine()) as db:
            finish(
                db,
                identity,
                organization_id,
                lease_id,
                error=str(exc),
                retry=isinstance(exc, OcrTimeout),
            )
        return
    except (SoftTimeLimitExceeded, OSError):
        with Session(engine()) as db:
            finish(db, identity, organization_id, lease_id, error="processing_timeout", retry=True)
        return
    except Exception:
        LOGGER.error("Unexpected extraction failure for job %s", identity)
        with Session(engine()) as db:
            finish(db, identity, organization_id, lease_id, error="processing_error", retry=True)
        return
    if result.get("notes") == "provider_capacity" and job.attempts < MAX_ATTEMPTS:
        with Session(engine()) as db:
            finish(db, identity, organization_id, lease_id, error="provider_capacity", retry=True)
        return
    if result.get("document_type") == "invoice" and isinstance(provider, LocalProvider):
        result["notes"] = "provider_not_configured" if opted_in else "provider_opt_in_off"
    with Session(engine()) as db:
        finish(db, identity, organization_id, lease_id, state=result)


queued_process = celery.task(name="documind.process", soft_time_limit=115, time_limit=125)(process)
queued_scan = celery.task(name="documind.scan")(scan)
queued_notify = celery.task(name="documind.notify", soft_time_limit=25, time_limit=30)(send_pending)
