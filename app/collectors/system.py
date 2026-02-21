import platform
import socket
import subprocess

import psutil


def collect_metrics() -> dict:
    """Snapshot of current system metrics via psutil."""
    disk = psutil.disk_usage("/")
    mem = psutil.virtual_memory()
    net = psutil.net_io_counters()

    return {
        "server_id": socket.gethostname(),
        "cpu_percent": psutil.cpu_percent(interval=1),
        "ram_percent": mem.percent,
        "ram_used_gb": round(mem.used / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "net_sent_mb": round(net.bytes_sent / (1024 ** 2), 2),
        "net_recv_mb": round(net.bytes_recv / (1024 ** 2), 2),
    }


def collect_server_info() -> dict:
    """Static server info."""
    uname = platform.uname()
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")

    return {
        "hostname": socket.gethostname(),
        "ip": _get_local_ip(),
        "os_name": uname.system,
        "os_version": uname.release,
        "ram_total_gb": round(mem.total / (1024 ** 3), 2),
        "cpu_cores": psutil.cpu_count(logical=True),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
    }


def collect_logs(since_seconds: int = 60) -> list[dict]:
    """Recent ERROR/WARNING/CRITICAL from journalctl."""
    try:
        out = subprocess.run(
            ["journalctl", "--since", f"-{since_seconds}s",
             "-p", "warning", "--no-pager", "-o", "short-iso", "-n", "50"],
            capture_output=True, text=True, timeout=10,
        )
        entries = []
        for line in out.stdout.strip().splitlines():
            if not line or line.startswith("--"):
                continue
            lower = line.lower()
            level = "ERROR" if "error" in lower or "crit" in lower else "WARNING"
            entries.append({"timestamp": "", "level": level, "message": line[:500]})
        return entries
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
