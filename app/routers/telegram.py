import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.llm import ask_llm
from app.services.digest import generate_digest
from app.config import settings

router = APIRouter(prefix="/webhook", tags=["Telegram"])
log = logging.getLogger(__name__)

_INTENT_SYSTEM = """Определи намерение пользователя. Ответь ОДНИМ словом:
- METRICS - спрашивает о текущих метриках
- DIGEST - просит отчёт/дайджест/статус
- SEARCH - ищет серверы по параметрам
- QUERY - задаёт вопрос по данным
- OTHER - не понятно"""

_CHAT_SYSTEM = "Ты - бот мониторинга серверов. Отвечай кратко, по делу, на русском."


@router.post("/telegram")
async def telegram_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Обработчик вебхука Telegram: определяет интент, выполняет, отвечает."""
    body = await request.json()
    message = body.get("message", {})
    text = message.get("text", "")
    chat_id = message.get("chat", {}).get("id")

    if not text or not chat_id:
        return {"ok": True}

    intent = (await ask_llm(text, system=_INTENT_SYSTEM)).strip().upper()

    if intent == "DIGEST":
        reply = await generate_digest(db)
    elif intent in ("METRICS", "QUERY", "SEARCH"):
        reply = await ask_llm(f"Пользователь спрашивает: {text}", system=_CHAT_SYSTEM)
    else:
        reply = "Не понял запрос. Попробуйте спросить о метриках или статусе серверов."

    await _send_telegram(chat_id, reply)
    return {"ok": True}


async def _send_telegram(chat_id: int, text: str):
    """Отправка сообщения через Telegram Bot API."""
    import httpx

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient() as client:
        await client.post(url, json={"chat_id": chat_id, "text": text})
