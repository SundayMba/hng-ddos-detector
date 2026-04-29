import subprocess
import time
from state import STATE


class IptablesBlocker:
    def __init__(self, config, audit, notifier):
        self.config = config
        self.audit = audit
        self.notifier = notifier

    def _duration_label(self, duration):
        if duration is None:
            return "permanent"
        return f"{duration}s"

    def block(self, ip: str, condition: str, rate: float):
        if not ip or ip in STATE.banned_ips:
            return

        schedule = self.config["unban_schedule_seconds"]
        previous_ban_count = STATE.ip_ban_counts[ip]
        ban_count = previous_ban_count + 1
        STATE.ip_ban_counts[ip] = ban_count

        if ban_count <= len(schedule):
            duration = schedule[ban_count - 1]
            permanent = False
        else:
            duration = None
            permanent = True

        subprocess.run(["iptables", "-A", "INPUT", "-s", ip, "-j", "DROP"], check=False)

        STATE.banned_ips[ip] = {
            "banned_at": time.time(),
            "duration": duration,
            "condition": condition,
            "rate": round(rate, 4),
            "ban_count": ban_count,
            "permanent": permanent,
        }

        duration_label = self._duration_label(duration)
        baseline = f"mean={STATE.effective_mean}, stddev={STATE.effective_stddev}"
        self.audit.write("BAN", ip, condition, round(rate, 4), baseline, duration_label)
        self.notifier.send("🚨 IP BANNED", {
            "ip": ip,
            "condition": condition,
            "current_rate": f"{round(rate, 4)} req/s",
            "baseline": baseline,
            "ban_duration": duration_label,
        })

    def unblock(self, ip: str):
        info = STATE.banned_ips.get(ip)
        if not info:
            return

        subprocess.run(["iptables", "-D", "INPUT", "-s", ip, "-j", "DROP"], check=False)
        baseline = f"mean={STATE.effective_mean}, stddev={STATE.effective_stddev}"
        self.audit.write(
            "UNBAN",
            ip,
            info["condition"],
            info["rate"],
            baseline,
            self._duration_label(info["duration"]),
        )
        self.notifier.send("✅ IP UNBANNED", {
            "ip": ip,
            "previous_condition": info["condition"],
            "previous_rate": info["rate"],
        })
        del STATE.banned_ips[ip]
