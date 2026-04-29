from utils import utc_now_iso
from state import STATE


class AuditLogger:
    def __init__(self, audit_file: str):
        self.audit_file = audit_file

    def write(self, action: str, ip: str, condition: str, rate, baseline, duration="-"):
        line = f"[{utc_now_iso()}] {action} {ip} | {condition} | rate={rate} | baseline={baseline} | duration={duration}"
        print(line, flush=True)
        STATE.audit_entries.append(line)
        with open(self.audit_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
