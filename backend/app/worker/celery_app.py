from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_process_init

from app.core.config import get_settings

_s = get_settings()

celery_app = Celery("growfolio", broker=_s.redis_url, backend=_s.redis_url, include=["app.worker.tasks"])
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    beat_schedule={
        # Mondays 03:30 IST, after the weekend's updates and before the week starts.
        "refresh-stale-insights": {
            "task": "app.worker.tasks.refresh_stale_insights",
            "schedule": crontab(minute=0, hour=22, day_of_week="sun"),
        },
        # Mondays 07:30 IST, so the week's digest is waiting when people start the week.
        "weekly-digests": {
            "task": "app.worker.tasks.send_weekly_digests",
            "schedule": crontab(minute=0, hour=2, day_of_week="mon"),
        },
    },
)


@worker_process_init.connect(weak=False)  # type: ignore[untyped-decorator]
def _init_telemetry(**_: object) -> None:
    # Per forked child: span exporters hold threads, which don't survive fork.
    from app.core.telemetry import configure_telemetry

    configure_telemetry("growfolio-worker", metrics_endpoint=False)
