"""In-process periodic job scheduler — replaces Celery beat.

Runs inside the same FastAPI process via APScheduler's background scheduler
(a Python thread, not a separate service). This is the direct consequence of
dropping Celery/Redis for free-tier hosting (see docs/known-limitations.md):
fine for a single-instance deployment, but note that running more than one
backend instance would run these jobs once per instance — not a concern at
the personal-use scale this project targets.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def _run_safely(name: str, fn) -> None:
    try:
        result = fn()
        logger.info("Scheduled job %s completed: %s", name, result)
    except Exception:
        logger.exception("Scheduled job %s failed", name)


def start_scheduler() -> None:
    from app.workers.tasks_anomaly import recompute_all_projects
    from app.workers.tasks_maintenance import purge_expired_exports
    from app.workers.tasks_verification import expire_stale_cache

    scheduler.add_job(
        lambda: _run_safely("expire_stale_cache", expire_stale_cache),
        "interval", hours=1, id="expire_stale_cache", replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_safely("purge_expired_exports", purge_expired_exports),
        "interval", hours=24, id="purge_expired_exports", replace_existing=True,
    )
    scheduler.add_job(
        lambda: _run_safely("recompute_all_projects", recompute_all_projects),
        "interval", hours=6, id="recompute_all_projects", replace_existing=True,
    )
    scheduler.start()
    logger.info("Background scheduler started (3 periodic jobs)")


def stop_scheduler() -> None:
    scheduler.shutdown(wait=False)
