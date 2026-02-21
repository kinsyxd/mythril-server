#!/usr/bin/env python3
"""
Агент мониторинга — ставится на удалённые серверы.
Собирает метрики (psutil) + логи (journalctl) и шлёт POST на Mythril Monitor.

Env-переменные:
  MONITOR_URL   — адрес Mythril Monitor (например http://192.168.1.10:8000)
  PUSH_INTERVAL — интервал отправки в секундах (по умолчанию 60)
"""

import os
import platform
import socket
import subprocess
import time

import psutil
import requests

MONITOR_URL = os.environ.get("MONITOR_URL", "http://localhost:8000")
PUSH_INTERVAL = int(os.environ.get("PUSH_INTERVAL", "60"))

# Необходимые уровни логов
_LOG_LEVELS = ("err", "warning", "crit")


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def collect_payload() -> dict:
    """Метрики + инфо о сервере — одним словарём."""
    disk = psutil.disk_usage("/")
    mem = psutil.virtual_memory()
    net = psutil.net_io_counters()
    uname = platform.uname()

    return {
        "server_id": socket.gethostname(),
        "cpu_percent": psutil.cpu_percent(interval=1),
        "ram_percent": mem.percent,
        "ram_used_gb": round(mem.used / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "net_sent_mb": round(net.bytes_sent / (1024 ** 2), 2),
        "net_recv_mb": round(net.bytes_recv / (1024 ** 2), 2),
        "hostname": socket.gethostname(),
        "ip": _get_local_ip(),
        "os_name": uname.system,
        "os_version": uname.release,
        "ram_total_gb": round(mem.total / (1024 ** 3), 2),
        "cpu_cores": psutil.cpu_count(logical=True),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
    }


def collect_logs() -> list[dict]:
    """Последние ошибки/предупреждения из journalctl за PUSH_INTERVAL."""
    try:
        out = subprocess.run(
            ["journalctl", "--since", f"-{PUSH_INTERVAL}s",
             "-p", "warning", "--no-pager", "-o", "short-iso", "-n", "50"],
            capture_output=True, text=True, timeout=10,
        )
        entries = []
        for line in out.stdout.strip().splitlines():
            if not line or line.startswith("--"):
                continue
            # Определяем уровень по ключевым словам
            lower = line.lower()
            level = "ERROR" if "error" in lower or "crit" in lower else "WARNING"
            entries.append({"timestamp": "", "level": level, "message": line[:500]})
        return entries
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []


def main():
    hostname = socket.gethostname()
    print(f"Agent started: {hostname} -> {MONITOR_URL} (interval {PUSH_INTERVAL}s)")

    while True:
        try:
            # Метрики
            payload = collect_payload()
            requests.post(f"{MONITOR_URL}/metrics/push", json=payload, timeout=10)

            # Логи
            logs = collect_logs()
            if logs:
                requests.post(
                    f"{MONITOR_URL}/metrics/push-logs",
                    json={"server_id": hostname, "entries": logs},
                    timeout=10,
                )

            print(f"[OK] CPU={payload['cpu_percent']}% RAM={payload['ram_percent']}% logs={len(logs)}")
        except Exception as e:
            print(f"[ERR] {e}")

        time.sleep(PUSH_INTERVAL)


if __name__ == "__main__":
    main()
