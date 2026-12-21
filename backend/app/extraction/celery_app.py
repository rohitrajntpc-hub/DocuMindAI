import json
from logging.config import dictConfig
from pathlib import Path

from celery import Celery
from celery.signals import setup_logging

from app.settings import Settings

celery = Celery(
    "documind",
    broker=Settings().redis_url,
    include=["app.extraction.tasks"],
)
celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "scan-queued-jobs": {"task": "documind.scan", "schedule": 10.0},
        "send-notifications": {"task": "documind.notify", "schedule": 30.0},
    },
)


def configure_logging(**kwargs: object) -> None:
    config = Path(__file__).resolve().parents[2] / "logging.json"
    if config.is_file():
        dictConfig(json.loads(config.read_text(encoding="utf-8")))


setup_logging.connect(configure_logging)
