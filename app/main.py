import asyncio
import logging
import socket
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, async_session
from app.models import Base, Metric, LogEntry as LogEntryModel
from app.collectors.system import collect_metrics, collect_logs
from app.routers import metrics, query, inventory, telegram, digest, debug
from app.services.scheduler import setup_scheduler

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parent.parent
_HOSTNAME = socket.gethostname()


async def _collect_loop():
    """Background metric + log collection loop."""
    while True:
        try:
            async with async_session() as db:
                db.add(Metric(**collect_metrics()))
                for entry in collect_logs(settings.collect_interval):
                    db.add(LogEntryModel(
                        server_id=_HOSTNAME,
                        level=entry["level"],
                        message=entry["message"],
                    ))
                await db.commit()
        except Exception as e:
            log.error(f"Metric collection error: {e}")
        await asyncio.sleep(settings.collect_interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    log.info("DB initialized")

    task = asyncio.create_task(_collect_loop())
    setup_scheduler()

    yield
    task.cancel()


app = FastAPI(
    title="Mythril Monitor",
    description="Server monitoring REST API with LLM integration",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(metrics.router)
app.include_router(query.router)
app.include_router(inventory.router)
app.include_router(telegram.router)
app.include_router(digest.router)
app.include_router(debug.router)


@app.get("/install.sh", include_in_schema=False)
async def get_install_script():
    return FileResponse(_ROOT / "install.sh", media_type="text/plain")


@app.get("/uninstall.sh", include_in_schema=False)
async def get_uninstall_script():
    return FileResponse(_ROOT / "uninstall.sh", media_type="text/plain")


@app.get("/static/agent.py", include_in_schema=False)
async def get_agent_script():
    return FileResponse(_ROOT / "agent.py", media_type="text/plain")


@app.get("/", tags=["Health"])
async def health():
    return {"status": "ok", "service": "mythril-monitor"}
