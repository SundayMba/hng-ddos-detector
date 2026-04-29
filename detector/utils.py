import json
from datetime import datetime, timezone


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def parse_nginx_json(line: str):
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    source_ip = data.get("source_ip") or data.get("real_ip")
    if source_ip and "," in source_ip:
        source_ip = source_ip.split(",")[0].strip()

    if not source_ip or source_ip == "-":
        source_ip = data.get("real_ip")

    return {
        "source_ip": source_ip,
        "timestamp": data.get("timestamp"),
        "method": data.get("method"),
        "path": data.get("path"),
        "status": int(data.get("status", 0)),
        "response_size": int(data.get("response_size", 0)),
    }
