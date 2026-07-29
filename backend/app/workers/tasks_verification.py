import logging
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update

from app.config import get_settings
from app.database import SessionLocal
from app.models.core import ProjectSettings
from app.models.events import BotVerification, LogEvent
from app.services.bot_verification import verify_bot_ip

logger = logging.getLogger(__name__)
settings = get_settings()
MAX_CONCURRENT_LOOKUPS = 5


def verify_pending_for_project(project_id: str) -> dict:
    db = SessionLocal()
    try:
        pid = uuid.UUID(project_id)
        project_settings = db.execute(
            select(ProjectSettings).where(ProjectSettings.project_id == pid)
        ).scalar_one_or_none()
        if project_settings and not project_settings.bot_verification_enabled:
            return {"status": "skipped", "reason": "bot_verification_enabled is false for this project"}

        cache_hours = project_settings.dns_cache_hours if project_settings else settings.DNS_VERIFICATION_CACHE_HOURS

        pairs = db.execute(
            select(LogEvent.client_ip, LogEvent.crawler_name)
            .where(LogEvent.project_id == pid, LogEvent.bot_verification_status == "pending")
            .distinct()
        ).all()

        if not pairs:
            return {"status": "no_pending_verifications"}

        now = datetime.now(UTC)
        results: dict[tuple[str, str], str] = {}

        def _lookup(ip: str, crawler_name: str):
            cached = db.execute(
                select(BotVerification).where(
                    BotVerification.project_id == pid,
                    BotVerification.client_ip == ip,
                    BotVerification.claimed_crawler_name == crawler_name,
                    BotVerification.expires_at > now,
                )
            ).scalar_one_or_none()
            if cached:
                return ip, crawler_name, cached.status, cached.reverse_dns_hostname, cached.forward_dns_confirmed, cached.error_detail
            outcome = verify_bot_ip(
                ip, crawler_name, settings.DNS_LOOKUP_TIMEOUT_SECONDS, settings.DNS_LOOKUP_RETRIES
            )
            return ip, crawler_name, outcome.status, outcome.reverse_dns_hostname, outcome.forward_dns_confirmed, outcome.error_detail

        with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_LOOKUPS) as executor:
            futures = [executor.submit(_lookup, ip, name) for ip, name in pairs if name]
            for future in as_completed(futures):
                ip, crawler_name, status, hostname, forward_confirmed, error_detail = future.result()
                results[(ip, crawler_name)] = status

                db.add(
                    BotVerification(
                        project_id=pid,
                        client_ip=ip,
                        claimed_crawler_name=crawler_name,
                        status=status,
                        reverse_dns_hostname=hostname,
                        forward_dns_confirmed=forward_confirmed,
                        checked_at=now,
                        expires_at=now + timedelta(hours=cache_hours),
                        error_detail=error_detail,
                    )
                )
                db.execute(
                    update(LogEvent)
                    .where(
                        LogEvent.project_id == pid,
                        LogEvent.client_ip == ip,
                        LogEvent.crawler_name == crawler_name,
                    )
                    .values(bot_verification_status=status, bot_verification_checked_at=now)
                )
        db.commit()
        return {"status": "completed", "checked_pairs": len(results)}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Bot verification failed for project %s", project_id)
        return {"status": "failed", "reason": str(exc)}
    finally:
        db.close()


def expire_stale_cache() -> dict:
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        result = db.execute(delete(BotVerification).where(BotVerification.expires_at < now))
        db.commit()
        return {"deleted": result.rowcount}  # type: ignore[attr-defined]
    finally:
        db.close()
