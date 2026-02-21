from datetime import datetime

from pydantic import BaseModel


# --- Метрики ---

class MetricOut(BaseModel):
    server_id: str
    timestamp: datetime
    cpu_percent: float
    ram_percent: float
    ram_used_gb: float
    disk_percent: float
    disk_used_gb: float
    net_sent_mb: float
    net_recv_mb: float

    model_config = {"from_attributes": True}


# --- Серверы ---

class ServerCreate(BaseModel):
    hostname: str
    ip: str
    os_name: str
    os_version: str
    ram_total_gb: float
    cpu_cores: int
    disk_total_gb: float
    tags: str = ""
    notes: str = ""


class ServerOut(ServerCreate):
    id: int
    model_config = {"from_attributes": True}


# --- NL-запросы ---

class NLQueryRequest(BaseModel):
    question: str


class NLQueryResponse(BaseModel):
    question: str
    sql: str
    result: list
    answer: str


# --- Дайджест ---

class DigestResponse(BaseModel):
    text: str
    generated_at: datetime


# --- Push от агентов ---

class MetricPush(BaseModel):
    """Метрики + инфо о сервере (для авторегистрации)."""
    server_id: str
    cpu_percent: float
    ram_percent: float
    ram_used_gb: float
    disk_percent: float
    disk_used_gb: float
    net_sent_mb: float
    net_recv_mb: float
    # Статика сервера
    hostname: str
    ip: str
    os_name: str
    os_version: str
    ram_total_gb: float
    cpu_cores: int
    disk_total_gb: float


class LogEntry(BaseModel):
    timestamp: str
    level: str
    message: str


class LogPush(BaseModel):
    server_id: str
    entries: list[LogEntry]
