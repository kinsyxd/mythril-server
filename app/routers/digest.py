from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import DigestResponse
from app.services.digest import generate_digest

router = APIRouter(prefix="/digest", tags=["Digest"])


@router.get("", response_model=DigestResponse)
async def get_digest(db: AsyncSession = Depends(get_db)):
    """Генерирует утренний дайджест по метрикам за 24 часа."""
    text = await generate_digest(db)
    return DigestResponse(text=text, generated_at=datetime.utcnow())
