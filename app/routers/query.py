from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import NLQueryRequest, NLQueryResponse
from app.services.llm import ask_llm

router = APIRouter(prefix="/query", tags=["NL Queries"])

# DDL для контекста LLM
_SCHEMA_DDL = """
CREATE TABLE metrics (
    id INTEGER PRIMARY KEY,
    server_id VARCHAR(100),
    timestamp DATETIME,
    cpu_percent FLOAT,
    ram_percent FLOAT,
    ram_used_gb FLOAT,
    disk_percent FLOAT,
    disk_used_gb FLOAT,
    net_sent_mb FLOAT,
    net_recv_mb FLOAT
);
CREATE TABLE servers (
    id INTEGER PRIMARY KEY,
    hostname VARCHAR(100) UNIQUE,
    ip VARCHAR(45),
    os_name VARCHAR(50),
    os_version VARCHAR(50),
    ram_total_gb FLOAT,
    cpu_cores INTEGER,
    disk_total_gb FLOAT,
    tags VARCHAR(500),
    notes TEXT
);
"""

_SYSTEM_PROMPT = f"""Ты — SQL-генератор для мониторинга серверов.
Схема БД:
{_SCHEMA_DDL}
Правила:
1. Генерируй ТОЛЬКО SELECT-запросы
2. Ответь ТОЛЬКО SQL-запросом, без пояснений
3. Для "последние N часов" используй: timestamp >= datetime('now', '-N hours')
4. Округляй числа через ROUND()"""

_ANSWER_SYSTEM = "Ты — помощник системного администратора. На основе SQL-запроса и результата дай краткий ответ на вопрос пользователя на русском языке."

_FORBIDDEN = {"drop", "delete", "update", "insert", "alter", "truncate", "create"}


@router.post("", response_model=NLQueryResponse)
async def nl_query(req: NLQueryRequest, db: AsyncSession = Depends(get_db)):
    """Переводит вопрос на естественном языке в SQL, выполняет, возвращает ответ."""

    # Генерация SQL
    sql = await ask_llm(req.question, system=_SYSTEM_PROMPT)
    sql = sql.strip().strip("```sql").strip("```").strip().rstrip(";")

    # Проверка безопасности
    words = set(sql.lower().split())
    if words & _FORBIDDEN:
        raise HTTPException(400, "Only SELECT queries allowed")

    if not sql.lower().startswith("select"):
        raise HTTPException(400, "Query must start with SELECT")

    # Выполнение
    try:
        result = await db.execute(text(sql))
        rows = [dict(r._mapping) for r in result.fetchall()]
    except Exception as e:
        raise HTTPException(400, f"SQL error: {e}")

    # Генерация человекочитаемого ответа
    answer_prompt = f"Вопрос: {req.question}\nSQL: {sql}\nРезультат: {rows}"
    answer = await ask_llm(answer_prompt, system=_ANSWER_SYSTEM)

    return NLQueryResponse(
        question=req.question,
        sql=sql,
        result=rows,
        answer=answer,
    )
