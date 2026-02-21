from datetime import datetime, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Metric, LogEntry
from app.services.llm import ask_llm

_SYSTEM = """Составь формальный отчёт по метрикам и логам серверов.
Формат: общий статус, проблемные серверы (если есть), анализ ошибок из логов, рекомендации.
Без эмодзи, без приветствий. Стиль — сухой технический отчёт."""


async def generate_digest(db: AsyncSession) -> str:
    """Собирает метрики и логи за 24ч и генерирует дайджест через LLM."""
    since = datetime.utcnow() - timedelta(hours=24)

    # Агрегация метрик по серверам
    stmt = (
        select(
            Metric.server_id,
            func.avg(Metric.cpu_percent).label("avg_cpu"),
            func.max(Metric.cpu_percent).label("max_cpu"),
            func.avg(Metric.ram_percent).label("avg_ram"),
            func.max(Metric.ram_percent).label("max_ram"),
            func.max(Metric.disk_percent).label("max_disk"),
            func.count().label("samples"),
        )
        .where(Metric.timestamp >= since)
        .group_by(Metric.server_id)
    )

    result = await db.execute(stmt)
    rows = result.mappings().all()

    if not rows:
        return "Нет данных за последние 24 часа."

    # Метрики
    parts = ["Метрики за последние 24 часа:"]
    for r in rows:
        parts.append(
            f"Сервер {r['server_id']}: "
            f"CPU avg={r['avg_cpu']:.1f}% max={r['max_cpu']:.1f}%, "
            f"RAM avg={r['avg_ram']:.1f}% max={r['max_ram']:.1f}%, "
            f"Disk max={r['max_disk']:.1f}%, "
            f"замеров: {r['samples']}"
        )

    # Логи (последние 50 ошибок/предупреждений)
    log_stmt = (
        select(LogEntry)
        .where(LogEntry.timestamp >= since)
        .order_by(LogEntry.timestamp.desc())
        .limit(50)
    )
    log_result = await db.execute(log_stmt)
    logs = log_result.scalars().all()

    if logs:
        parts.append("\nОшибки и предупреждения из логов:")
        for log in logs:
            parts.append(f"[{log.server_id}] {log.level}: {log.message}")

    return await ask_llm("\n".join(parts), system=_SYSTEM)
