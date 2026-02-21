from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.collectors.system import collect_metrics
from app.database import get_db
from app.models import Metric, Server, LogEntry as LogEntryModel
from app.schemas import MetricOut, MetricPush, LogPush

router = APIRouter(prefix="/metrics", tags=["Metrics"])

# Маппинг строковых периодов в timedelta
_PERIODS = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}


@router.get("", response_model=dict)
async def get_current_metrics():
    """Текущие метрики системы в реальном времени."""
    return collect_metrics()


@router.get("/history", response_model=list[MetricOut])
async def get_history(
    server_id: str | None = None,
    period: str = Query("1h", enum=list(_PERIODS.keys())),
    db: AsyncSession = Depends(get_db),
):
    """История метрик из БД за указанный период."""
    since = datetime.utcnow() - _PERIODS[period]
    stmt = select(Metric).where(Metric.timestamp >= since)

    if server_id:
        stmt = stmt.where(Metric.server_id == server_id)

    stmt = stmt.order_by(Metric.timestamp.desc()).limit(500)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/push", status_code=201)
async def push_metrics(data: MetricPush, db: AsyncSession = Depends(get_db)):
    """Приём метрик от удалённого агента + авторегистрация сервера."""
    # Сохраняем метрику
    db.add(Metric(
        server_id=data.server_id,
        cpu_percent=data.cpu_percent, ram_percent=data.ram_percent,
        ram_used_gb=data.ram_used_gb, disk_percent=data.disk_percent,
        disk_used_gb=data.disk_used_gb, net_sent_mb=data.net_sent_mb,
        net_recv_mb=data.net_recv_mb,
    ))

    # Upsert сервера - создаём или обновляем
    result = await db.execute(
        select(Server).where(Server.hostname == data.hostname)
    )
    server = result.scalar_one_or_none()
    if server:
        server.ip = data.ip
        server.os_name = data.os_name
        server.os_version = data.os_version
        server.ram_total_gb = data.ram_total_gb
        server.cpu_cores = data.cpu_cores
        server.disk_total_gb = data.disk_total_gb
    else:
        db.add(Server(
            hostname=data.hostname, ip=data.ip,
            os_name=data.os_name, os_version=data.os_version,
            ram_total_gb=data.ram_total_gb, cpu_cores=data.cpu_cores,
            disk_total_gb=data.disk_total_gb,
        ))

    await db.commit()
    return {"status": "ok"}


@router.post("/push-logs", status_code=201)
async def push_logs(data: LogPush, db: AsyncSession = Depends(get_db)):
    """Приём лог-записей от удалённого агента."""
    for entry in data.entries:
        db.add(LogEntryModel(
            server_id=data.server_id,
            level=entry.level,
            message=entry.message,
        ))
    await db.commit()
    return {"status": "ok", "count": len(data.entries)}
