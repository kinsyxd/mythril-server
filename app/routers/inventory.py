from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Server
from app.schemas import ServerCreate, ServerOut, NLQueryRequest
from app.services.llm import ask_llm

router = APIRouter(prefix="/inventory", tags=["Inventory"])

_SEARCH_SYSTEM = """Ты - помощник для поиска серверов в базе данных.
Таблица servers: id, hostname, ip, os_name, os_version, ram_total_gb, cpu_cores, disk_total_gb, tags, notes.
По запросу пользователя сгенерируй SQL WHERE-условие (без SELECT, без FROM).
Ответь ТОЛЬКО SQL-условием. Пример: os_name = 'Linux' AND ram_total_gb < 4"""

_FORBIDDEN = {"drop", "delete", "update", "insert", "alter", "truncate", "create"}


@router.get("", response_model=list[ServerOut])
async def list_servers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Server))
    return result.scalars().all()


@router.post("", response_model=ServerOut, status_code=201)
async def add_server(data: ServerCreate, db: AsyncSession = Depends(get_db)):
    server = Server(**data.model_dump())
    db.add(server)
    await db.commit()
    await db.refresh(server)
    return server


@router.post("/search", response_model=list[ServerOut])
async def search_servers(req: NLQueryRequest, db: AsyncSession = Depends(get_db)):
    """NL-поиск: текстовый запрос -> SQL WHERE -> результат."""
    where_clause = await ask_llm(req.question, system=_SEARCH_SYSTEM)
    where_clause = where_clause.strip().strip(";")

    # Защита от деструктивных запросов
    if set(where_clause.lower().split()) & _FORBIDDEN:
        raise HTTPException(400, "Unsafe query generated")

    try:
        sql = f"SELECT * FROM servers WHERE {where_clause}"
        result = await db.execute(text(sql))
        rows = result.mappings().all()
        return [ServerOut(**row) for row in rows]
    except Exception as e:
        raise HTTPException(400, f"Query execution error: {e}")
