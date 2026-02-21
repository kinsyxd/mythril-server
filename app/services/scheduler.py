import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.database import async_session
from app.services.digest import generate_digest

log = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def _morning_digest_job():
    """Крон-задача: генерация и отправка утреннего дайджеста."""
    async with async_session() as db:
        text = await generate_digest(db)

    if settings.telegram_bot_token and settings.telegram_chat_id:
        import httpx
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient() as client:
            await client.post(url, json={
                "chat_id": settings.telegram_chat_id,
                "text": text,
            })
        log.info("Morning digest sent")
    else:
        log.warning("Telegram not configured, digest skipped")


def setup_scheduler():
    """Регистрирует крон-задачи."""
    scheduler.add_job(
        _morning_digest_job,
        CronTrigger(hour=settings.digest_hour, minute=0),
        id="morning_digest",
        replace_existing=True,
    )
    scheduler.start()
    log.info(f"Scheduler started, digest at {settings.digest_hour}:00")
