import time
from state import STATE


class Unbanner:
    def __init__(self, blocker):
        self.blocker = blocker

    def run_forever(self):
        while True:
            now = time.time()
            for ip, info in list(STATE.banned_ips.items()):
                if info.get("permanent"):
                    continue
                duration = info.get("duration")
                if duration and now - info["banned_at"] >= duration:
                    self.blocker.unblock(ip)
            time.sleep(5)
