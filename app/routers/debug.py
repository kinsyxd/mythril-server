import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.collectors.system import collect_metrics, collect_server_info
from app.models import Metric
from app.services.digest import generate_digest

router = APIRouter(prefix="/debug", tags=["Debug"])
log = logging.getLogger(__name__)


async def _send_tg(text: str) -> dict:
    """Отправляет сообщение в Telegram и возвращает результат."""
    import httpx

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient() as client:
        r = await client.post(url, json={
            "chat_id": settings.telegram_chat_id,
            "text": text,
        })
        return r.json()


@router.post("/send-digest")
async def send_digest_now(db: AsyncSession = Depends(get_db)):
    """Сгенерировать и отправить дайджест в Telegram прямо сейчас."""
    text = await generate_digest(db)
    result = await _send_tg(text)
    return {"digest": text, "telegram": result}


@router.post("/send-message")
async def send_message(text: str = "Test message from Mythril Monitor"):
    """Отправить произвольное сообщение в Telegram."""
    result = await _send_tg(text)
    return {"text": text, "telegram": result}


@router.post("/collect")
async def force_collect(db: AsyncSession = Depends(get_db)):
    """Принудительно собрать метрики и сохранить в БД."""
    data = collect_metrics()
    db.add(Metric(**data))
    await db.commit()
    return {"saved": data}


@router.get("/server-info")
async def server_info():
    """Информация о текущем сервере (hostname, IP, OS, ресурсы)."""
    return collect_server_info()


@router.get("/config")
async def show_config():
    """Текущая конфигурация (без секретов)."""
    return {
        "database_url": settings.database_url,
        "llm_model": settings.llm_model,
        "llm_base_url": settings.llm_base_url,
        "collect_interval": settings.collect_interval,
        "digest_hour": settings.digest_hour,
        "telegram_configured": bool(settings.telegram_bot_token),
    }
